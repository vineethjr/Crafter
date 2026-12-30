package io.github.vineethjr.crafter;

import android.accessibilityservice.AccessibilityService;
import android.app.*;
import android.content.*;
import android.content.pm.PackageManager;
import android.graphics.*;
import android.graphics.drawable.GradientDrawable;
import android.os.*;
import android.speech.*;
import android.view.*;
import android.view.accessibility.*;
import android.widget.*;
import java.util.*;

/** Local editor-only accessibility overlay. No global gestures, input injection or saved window text. */
public final class LiveAssist extends AccessibilityService {
    static final Set<String> EDITORS=new HashSet<>(Arrays.asList("com.camerasideas.instashot","com.alightcreative.motion",
        "com.lemon.lvoverseas","com.frontrow.vlog","com.nexstreaming.app.kinemasterfree","com.wondershare.filmorago"));
    static LiveAssist instance;
    final Handler h=new Handler(Looper.getMainLooper());
    WindowManager wm;
    WindowManager.LayoutParams lp;
    LinearLayout panel;
    TextView state,detail;
    SharedPreferences settings;
    String pkg="",mode="off",last="",lastAction="";
    long lastAt,deadline,absent,refreshAt;
    int session,errors;
    boolean asked,local,starting;
    SpeechRecognizer recognizer;
    View mark;
    int dp(int v){return Math.round(v*getResources().getDisplayMetrics().density);}
    String foregroundPackage(){
        AccessibilityNodeInfo root=getRootInActiveWindow();
        if(root==null)return "";
        String name=String.valueOf(root.getPackageName());
        root.recycle();
        return name;
    }
    boolean selected(String name){
        return EDITORS.contains(name)&&settings.getBoolean(name,false)&&settings.getBoolean("live_enabled",false);
    }
    boolean valid(){
        return selected(pkg)&&!getSystemService(KeyguardManager.class).isKeyguardLocked()
            &&getSystemService(PowerManager.class).isInteractive()&&pkg.equals(foregroundPackage());
    }
    public void onServiceConnected(){
        instance=this;wm=getSystemService(WindowManager.class);settings=getSharedPreferences("editors",0);

        h.post(watch);
    }
    public void onInterrupt(){leave();}
    // Only allowlisted action names and session state. No window content, identifiers or voice text.
    @Override protected void dump(java.io.FileDescriptor fd,java.io.PrintWriter out,String[] args){
        out.println("CrafterLive mode="+mode+" active="+(!pkg.isEmpty())+" tools="+visibleTools+
            " voice="+(recognizer!=null)+" error="+speechError+" action="+lastAction);
    }
    volatile String visibleTools="-";
    volatile int speechError=0;
    public void onDestroy(){
        h.removeCallbacksAndMessages(null);leave();instance=null;super.onDestroy();
    }
    public void onAccessibilityEvent(AccessibilityEvent e){
        if(settings==null||!selected(String.valueOf(e.getPackageName())))return;
        if(e.getEventType()==AccessibilityEvent.TYPE_VIEW_CLICKED){
            AccessibilityNodeInfo n=e.getSource();
            if(n!=null){
                boolean video=!n.isPassword()&&!n.isEditable()&&("video".equals(LiveCommands.clean(n.getText()))||
                    "video".equals(LiveCommands.clean(n.getContentDescription())));
                n.recycle();
                if(video)h.postDelayed(()->{if(valid()&&!asked&&"idle".equals(mode))ask();},450);
            }
        }
    }
    final Runnable watch=new Runnable(){
        public void run(){
            try{
                if(!settings.getBoolean("live_enabled",false)||getSystemService(KeyguardManager.class).isKeyguardLocked()||
                    !getSystemService(PowerManager.class).isInteractive()){if(!pkg.isEmpty())leave();return;}
                if(starting)return;
                String active=foregroundPackage();
                if(!selected(active)){
                    if(pkg.isEmpty())return;
                    if(active.isEmpty()&&absent==0){absent=SystemClock.elapsedRealtime();return;}
                    leave();return;
                }
                absent=0;
                if(!pkg.equals(active)){
                    leave();pkg=active;asked=false;showIdle();
                }
                if("idle".equals(mode)&&!asked){
                    Set<String> controls=scan().keySet();
                    if(controls.contains("Split")||controls.contains("Trim")||controls.contains("Canvas")||
                       (controls.size()>=2&&(controls.contains("Play")||controls.contains("Undo")||controls.contains("Text")))||
                       screenHint){ask();}
                }
                if("tools".equals(mode)&&mark==null&&SystemClock.elapsedRealtime()-refreshAt>2000){
                    refreshAt=SystemClock.elapsedRealtime();
                    String old=visibleTools;scan();if(!old.equals(visibleTools))tools();
                }
                if("live".equals(mode)&&SystemClock.elapsedRealtime()>deadline)pause("Timed out");
            }catch(RuntimeException ex){leave();}
            finally{h.postDelayed(this,pkg.isEmpty()?750:400);}
        }
    };
    void leave(){
        endVoice();removePanel();pkg="";asked=false;absent=0;mode="off";lastAction="";visibleTools="-";
    }
    void removePanel(){
        if(panel!=null&&panel.isAttachedToWindow())wm.removeViewImmediate(panel);
        panel=null;state=null;detail=null;
        if(mark!=null&&mark.isAttachedToWindow())wm.removeViewImmediate(mark);
        mark=null;
    }
    WindowManager.LayoutParams params(){
        WindowManager.LayoutParams p=new WindowManager.LayoutParams(-2,-2,WindowManager.LayoutParams.TYPE_ACCESSIBILITY_OVERLAY,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE|WindowManager.LayoutParams.FLAG_NOT_TOUCH_MODAL,PixelFormat.TRANSLUCENT);
        p.gravity=Gravity.TOP|Gravity.RIGHT;p.x=dp(8);p.y=dp(135);return p;
    }
    static final int GREEN=0xffbafa79,DARK=0xff111923,WHITE=0xfff2f6fa;
    GradientDrawable shape(int color,int radius){
        GradientDrawable d=new GradientDrawable();d.setColor(color);d.setCornerRadius(dp(radius));return d;
    }
    TextView text(LinearLayout parent,String caption,int color,int size){
        TextView t=new TextView(this);t.setText(caption);t.setTextColor(color);t.setTextSize(size);
        t.setPadding(dp(6),dp(5),dp(6),dp(5));t.setMaxWidth(dp(228));parent.addView(t);return t;
    }
    void build(String next){
        removePanel();mode=next;
        if(lp==null)lp=params();
        panel=new LinearLayout(this);panel.setOrientation(LinearLayout.VERTICAL);
        panel.setBackground(shape(0xf5111923,18));panel.setPadding(dp(5),dp(5),dp(5),dp(5));
        state=text(panel,"Crafter",GREEN,14);state.setTypeface(Typeface.DEFAULT_BOLD);
        state.setOnTouchListener(new View.OnTouchListener(){
            float x,y;int left,top;
            public boolean onTouch(View v,MotionEvent e){
                if(e.getAction()==MotionEvent.ACTION_DOWN){x=e.getRawX();y=e.getRawY();left=lp.x;top=lp.y;return true;}
                if(e.getAction()==MotionEvent.ACTION_MOVE&&panel!=null){
                    lp.x=left+(int)(x-e.getRawX());lp.y=top+(int)(e.getRawY()-y);clamp();wm.updateViewLayout(panel,lp);
                }
                if(e.getAction()==MotionEvent.ACTION_UP&&Math.hypot(x-e.getRawX(),y-e.getRawY())<dp(6))v.performClick();
                return true;
            }
        });
    }
    void clamp(){
        android.util.DisplayMetrics d=getResources().getDisplayMetrics();
        lp.x=Math.max(0,Math.min(lp.x,d.widthPixels-panel.getMeasuredWidth()-dp(6)));
        lp.y=Math.max(0,Math.min(lp.y,d.heightPixels-panel.getMeasuredHeight()-dp(64)));
    }
    void attach(){panel.measure(0,0);clamp();wm.addView(panel,lp);}
    LinearLayout row(){
        LinearLayout r=new LinearLayout(this);panel.addView(r);return r;
    }
    void action(LinearLayout r,String name,boolean hot,Runnable f){
        TextView v=text(r,name,hot?DARK:WHITE,13);
        v.setGravity(Gravity.CENTER);v.setBackground(shape(hot?GREEN:0xff314151,12));v.setMinHeight(dp(40));v.setMinWidth(dp(48));
        v.setOnClickListener(w->f.run());((LinearLayout.LayoutParams)v.getLayoutParams()).setMargins(dp(2),0,dp(2),0);
    }
    void showIdle(){
        build("idle");state.setText("C  •");state.setContentDescription("Crafter assistant");state.setMinHeight(dp(36));
        state.setOnClickListener(v->ask());attach();
    }
    void ask(){
        if(!valid())return;
        asked=true;build("ask");state.setText("Crafter  /  Assist?");
        text(panel,"Do you need me to assist?",WHITE,14);
        LinearLayout r=row();action(r,"Yes · voice",true,this::startVoice);action(r,"Tools",false,this::tools);
        action(r,"No",false,()->{removePanel();mode="dismissed";});attach();
    }
    void tools(){
        endVoice();if(!valid()){leave();return;}
        build("tools");state.setText("Crafter  /  Visible tools");
        List<String> keys=new ArrayList<>(scan().keySet());
        detail=text(panel,keys.isEmpty()?"No labeled tools. Select a clip or open its toolbar.":"Tap a tool to use it here.",WHITE,12);
        LinearLayout r=null;
        for(int i=0;i<Math.min(10,keys.size());i++){
            if(i%2==0)r=row();
            String key=keys.get(i);action(r,key,false,()->perform(key));
        }
        r=row();action(r,"Voice",true,this::startVoice);action(r,"Refresh",false,this::tools);action(r,"Hide",false,this::showIdle);attach();
    }
    void pause(String why){
        endVoice();if(pkg.isEmpty()||!valid()){leave();return;}
        build("paused");state.setText("Crafter  /  Mic off");detail=text(panel,why,WHITE,12);
        LinearLayout r=row();action(r,"Listen",true,this::startVoice);action(r,"Tools",false,this::tools);action(r,"Hide",false,this::showIdle);attach();
    }
    void message(String msg){if(detail!=null)detail.setText(msg);}
    boolean screenHint;
    Map<String,Map<String,AccessibilityNodeInfo>> scan(){
        Map<String,Map<String,AccessibilityNodeInfo>> found=new LinkedHashMap<>();
        screenHint=false;
        AccessibilityNodeInfo root=getRootInActiveWindow();
        if(root==null||!pkg.contentEquals(String.valueOf(root.getPackageName()))||!selected(pkg))return found;
        ArrayDeque<AccessibilityNodeInfo> q=new ArrayDeque<>();q.add(root);
        int count=0;
        while(!q.isEmpty()&&++count<=450){
            AccessibilityNodeInfo n=q.remove();
            if(n.isPassword()||n.isEditable()||!pkg.equals(String.valueOf(n.getPackageName())))continue;
            if(n.isVisibleToUser()&&n.isEnabled()){
                String id=n.getViewIdResourceName();
                String shortId=id==null?"":id.substring(id.lastIndexOf('/')+1).toLowerCase(Locale.ROOT);
                if(shortId.contains("timeline")||shortId.contains("video_editor")||shortId.contains("videotrack"))screenHint=true;
                String a=LiveCommands.label(n.getContentDescription());
                if(a==null)a=LiveCommands.label(n.getText());
                if(a==null&&LiveCommands.clean(n.getText()).isEmpty()&&LiveCommands.clean(n.getContentDescription()).isEmpty())a=LiveCommands.id(id);
                if(a!=null){
                    AccessibilityNodeInfo target=n;
                    for(int depth=0;depth<3&&target!=null&&!target.isClickable();depth++)target=target.getParent();
                    if(target!=null&&target.isClickable()&&target.isEnabled()&&target.isVisibleToUser()&&!target.isEditable()&&!target.isPassword()
                        &&pkg.equals(String.valueOf(target.getPackageName()))){
                        Rect rect=new Rect();target.getBoundsInScreen(rect);
                        if(!rect.isEmpty()&&rect.height()<dp(200)){
                            if(!found.containsKey(a))found.put(a,new LinkedHashMap<>());
                            found.get(a).put(rect.flattenToString(),target);
                        }
                    }
                }
            }
            for(int i=0;i<n.getChildCount()&&q.size()<450;i++){AccessibilityNodeInfo c=n.getChild(i);if(c!=null)q.add(c);}
        }
        visibleTools=String.join(",",found.keySet());
        return found;
    }
    void perform(String action){
        if(!valid()){leave();return;}
        if(action==null){message("Try Play, Split here, Undo or Help. Timed cuts need a playhead.");return;}
        if(action.equals("Stop")){pause("Stopped");return;}
        Map<String,Map<String,AccessibilityNodeInfo>> controls=scan();
        if(action.equals("Controls")){message(controls.isEmpty()?"Select a clip first":String.join(", ",controls.keySet()));return;}
        Map<String,AccessibilityNodeInfo> options=controls.get(action);
        if(options==null){message(action+" unavailable. Show that button in the editor.");return;}
        if(options.size()!=1){message("Multiple "+action+" buttons. Select one manually.");return;}
        String bounds=options.keySet().iterator().next();
        Rect b=Rect.unflattenFromString(bounds);
        if(b==null)return;
        int[] xy=new int[2];panel.getLocationOnScreen(xy);
        if(Rect.intersects(b,new Rect(xy[0],xy[1],xy[0]+panel.getWidth(),xy[1]+panel.getHeight()))){
            message("Drag Crafter away from "+action+" and retry.");return;
        }
        if(mark!=null)return;
        View ring=new View(this);GradientDrawable border=shape(0x3028ff70,10);border.setStroke(dp(3),GREEN);ring.setBackground(border);
        WindowManager.LayoutParams pos=params();pos.flags|=WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE|WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN;
        pos.gravity=Gravity.LEFT|Gravity.TOP;pos.x=b.left;pos.y=b.top;pos.width=b.width();pos.height=b.height();
        wm.addView(ring,pos);mark=ring;int generation=session;
        message("→ "+action);
        h.postDelayed(()->{
            if(mark!=ring)return;
            wm.removeViewImmediate(ring);mark=null;
            if(generation!=session||!valid())return;
            Map<String,AccessibilityNodeInfo> matches=scan().get(action);
            AccessibilityNodeInfo item=matches!=null&&matches.size()==1?matches.get(bounds):null;
            boolean ok=item!=null&&item.refresh()&&item.performAction(AccessibilityNodeInfo.ACTION_CLICK);
            lastAction=ok?action:"";
            message(ok?"Tapped "+action+" · check timeline":"Button changed. No tap.");
        },320);
    }


    void startVoice(){
        if(!valid()||starting)return;
        if(checkSelfPermission(android.Manifest.permission.RECORD_AUDIO)!=PackageManager.PERMISSION_GRANTED){
            pause("Allow microphone in Crafter setup first.");return;
        }
        local=Build.VERSION.SDK_INT>=31&&SpeechRecognizer.isOnDeviceRecognitionAvailable(this);
        if(!local&&(!settings.getBoolean("live_provider",false)||!SpeechRecognizer.isRecognitionAvailable(this))){
            pause("No offline speech. Enable phone speech in Crafter setup or use Tools.");return;
        }
        speechError=0;endVoice();starting=true;int gen=session;
        state.setText("Starting mic…");
        try{
            startActivity(new Intent(this,VoiceGate.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK|Intent.FLAG_ACTIVITY_EXCLUDE_FROM_RECENTS));
        }catch(RuntimeException ex){starting=false;pause("Android blocked mic start. Use Tools.");return;}
        h.postDelayed(()->{if(gen==session&&starting){starting=false;pause("Mic unavailable. Tap Tools.");}},5500);
    }
    public static class VoiceGate extends Activity {
        boolean requested;
        protected void onResume(){
            super.onResume();
            if(!requested&&instance!=null&&instance.starting){
                requested=true;
                try{startForegroundService(new Intent(this,MicSession.class));}
                catch(RuntimeException ignored){}
            }
            getWindow().getDecorView().postDelayed(this::finish,180);
        }
    }
    public static class MicSession extends Service {
        public IBinder onBind(Intent i){return null;}
        public int onStartCommand(Intent i,int flags,int id){
            NotificationManager manager=getSystemService(NotificationManager.class);
            manager.createNotificationChannel(new NotificationChannel("live_mic","Live voice",NotificationManager.IMPORTANCE_LOW));
            PendingIntent stop=PendingIntent.getService(this,22,new Intent(this,MicSession.class).setAction("STOP"),
                PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_UPDATE_CURRENT);
            if("STOP".equals(i.getAction())||instance==null||!instance.starting){
                if(instance!=null&&"STOP".equals(i.getAction()))instance.pause("Stopped");
                stopSelf();return START_NOT_STICKY;
            }
            try{
                startForeground(43,new Notification.Builder(this,"live_mic").setSmallIcon(android.R.drawable.ic_btn_speak_now)
                    .setContentTitle("Crafter • Voice session").setContentText("Tap to stop listening")
                    .setContentIntent(stop).setOngoing(true).build(),android.content.pm.ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE);
                LiveAssist owner=instance;
                owner.h.postDelayed(()->{if(owner.starting&&owner==instance)owner.begin();},450);
            }catch(RuntimeException ex){stopSelf();}
            return START_NOT_STICKY;
        }
        public void onDestroy(){
            if(instance!=null&&"live".equals(instance.mode))instance.pause("Mic session ended");
            super.onDestroy();
        }
    }
    void begin(){
        starting=false;
        if(!valid()){leave();return;}
        build("live");state.setText("◉  Starting…");
        detail=text(panel,"Play · Split here · Undo",WHITE,12);
        detail.setMaxWidth(dp(160));detail.setMaxLines(3);
        LinearLayout r=row();action(r,"Pause mic",true,()->pause("Mic paused"));action(r,"×",false,()->{endVoice();showIdle();});attach();
        deadline=SystemClock.elapsedRealtime()+120000;errors=0;last="";
        listen(session);
    }
    void clearRecognizer(){
        SpeechRecognizer old=recognizer;recognizer=null;
        if(old!=null){old.cancel();old.destroy();}
    }
    void endVoice(){
        session++;starting=false;clearRecognizer();
        if("live".equals(mode))mode="off";
        stopService(new Intent(this,MicSession.class));
    }
    void listen(int gen){
        if(gen!=session||!"live".equals(mode))return;
        if(!valid()){leave();return;}
        try{
            boolean offline=local;
            SpeechRecognizer sr=offline?SpeechRecognizer.createOnDeviceSpeechRecognizer(this):SpeechRecognizer.createSpeechRecognizer(this);
            recognizer=sr;
            sr.setRecognitionListener(new RecognitionListener(){
                boolean live(){return gen==session&&recognizer==sr&&"live".equals(mode);}
                public void onReadyForSpeech(Bundle b){if(live())state.setText(offline?"● Listening":"● Phone mic");}
                public void onBeginningOfSpeech(){if(live())state.setText("● Hearing…");}
                public void onRmsChanged(float v){if(live())state.setText("● Listening "+"▮▮▮▮▮".substring(0,Math.max(1,Math.min(5,(int)v/2+1))));}
                public void onBufferReceived(byte[] b){}
                public void onEndOfSpeech(){if(live())state.setText("Processing…");}
                public void onEvent(int a,Bundle b){}
                public void onPartialResults(Bundle b){
                    if(!live())return;
                    ArrayList<String> words=b.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION);
                    if(words!=null&&!words.isEmpty())message(words.get(0));
                }
                public void onError(int code){
                    if(!live())return;
                    speechError=code;
                    clearRecognizer();
                    if(code==6||code==7){
                        state.setText("Waiting…");
                        h.postDelayed(()->listen(gen),650);return;
                    }
                    if(offline&&settings.getBoolean("live_provider",false)&&code!=9&&SpeechRecognizer.isRecognitionAvailable(LiveAssist.this)){
                        local=false;state.setText("Phone speech…");h.postDelayed(()->listen(gen),550);return;
                    }
                    if(code==8&&++errors<=2){h.postDelayed(()->listen(gen),1200);return;}
                    pause("Speech error "+code+". Try phone speech in setup or Tools.");
                }
                public void onResults(Bundle b){
                    if(!live())return;
                    ArrayList<String> result=b.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION);
                    clearRecognizer();state.setText("Checking…");
                    if(result!=null&&!result.isEmpty()){
                        String raw=result.get(0);
                        String command=LiveCommands.parse(raw);
                        long now=SystemClock.elapsedRealtime();
                        if(!raw.equals(last)||now-lastAt>1600){last=raw;lastAt=now;perform(command);}
                    }
                    h.postDelayed(()->listen(gen),700);
                }
            });
            Intent intent=new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
                .putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL,RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
                .putExtra(RecognizerIntent.EXTRA_LANGUAGE,"en-IN").putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS,true)
                .putExtra(RecognizerIntent.EXTRA_PREFER_OFFLINE,offline);
            sr.startListening(intent);
            h.postDelayed(()->{if(gen==session&&recognizer==sr)pause("Speech timed out. Tap Listen.");},20000);
        }catch(RuntimeException ex){pause("Cannot start speech. Use Tools.");}
    }
}
