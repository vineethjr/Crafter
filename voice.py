"""Default Windows input, mono PCM, 100 ms buffers. No recording files."""
import ctypes as C
from collections import deque
from pathlib import Path
import numpy as np

mm=C.windll.winmm
P=C.c_void_p
D=C.c_uint32


class Header(C.Structure):
    _fields_=[('data',P),('size',D),('used',D),('user',P),('flags',D),
              ('loops',D),('next',P),('reserved',P)]


def check(code):
    if code:
        buf=C.create_unicode_buffer(256)
        mm.waveInGetErrorTextW(code,buf,256)
        raise RuntimeError(buf.value or f'Microphone error {code}')


def blocks(stop):
    fmt=(C.c_ushort*9)(1,1,16000,0,32000,0,2,16,0)
    device=P()
    check(mm.waveInOpen(C.byref(device),-1,C.byref(fmt),0,0,0))
    buffers=[]
    try:
        for _ in range(12):
            buf=C.create_string_buffer(3200)
            header=Header(C.addressof(buf),3200)
            check(mm.waveInPrepareHeader(device,C.byref(header),C.sizeof(header)))
            buffers.append((header,buf))
            check(mm.waveInAddBuffer(device,C.byref(header),C.sizeof(header)))
        check(mm.waveInStart(device))
        while not stop.is_set():
            for header,buf in buffers:
                while not header.flags&1:
                    if stop.wait(.02): return
                if stop.is_set(): return
                yield np.frombuffer(buf.raw[:header.used],dtype='<i2').astype('float32')/32768
                check(mm.waveInAddBuffer(device,C.byref(header),C.sizeof(header)))
    finally:
        mm.waveInReset(device)
        for header,buf in buffers:
            mm.waveInUnprepareHeader(device,C.byref(header),C.sizeof(header))
        mm.waveInClose(device)


def decode(model,audio):
    return model.transcribe(audio,language='en',fp16=False,temperature=0,
                            condition_on_previous_text=False,verbose=None)['text'].strip()


def listen(stop,send):
    import whisper,torch
    torch.set_num_threads(4)
    weights=Path.home()/'.cache/whisper/base.pt'
    model=whisper.load_model(str(weights) if weights.exists() else 'base')
    while not stop.is_set():
        pre=deque(maxlen=3)
        phrase=[]
        quiet=0
        stream=blocks(stop)
        try:
            send('status','Listening locally  /  pause after each command')
            for b in stream:
                loud=np.sqrt(np.mean(b*b))>.012
                if not phrase:
                    pre.append(b)
                    if not loud: continue
                    phrase.extend(pre)
                else: phrase.append(b)
                quiet=0 if loud else quiet+1
                if quiet>=6 or len(phrase)>=120: break
        finally: stream.close()
        if stop.is_set(): return
        if len(phrase)>=9:
            send('status','Transcribing locally...')
            result=decode(model,np.concatenate(phrase))
            if result and not stop.is_set(): send('heard',result)
