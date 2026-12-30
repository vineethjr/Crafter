using System;
using System.IO;
using System.IO.Compression;
using System.Diagnostics;
using System.Reflection;
using System.Windows.Forms;

class Setup {
    static string local=Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
    static string home=Path.Combine(local,"Crafter","Studio-0.3");
    static bool Run(string program,string args,bool quiet) {
        try {
            var info=new ProcessStartInfo(program,args);
            info.WorkingDirectory=home;
            info.UseShellExecute=false;
            info.CreateNoWindow=quiet;
            using(var p=Process.Start(info)){p.WaitForExit();return p.ExitCode==0;}
        } catch(System.ComponentModel.Win32Exception){return false;}
    }
    static string Quote(string s){return "\""+s+"\"";}
    static bool Yes(string msg){return MessageBox.Show(msg,"Crafter setup",MessageBoxButtons.YesNo,MessageBoxIcon.Question)==DialogResult.Yes;}
    static void Extract() {
        Directory.CreateDirectory(home);
        using(var stream=Assembly.GetExecutingAssembly().GetManifestResourceStream("Studio.zip"))
        using(var zip=new ZipArchive(stream,ZipArchiveMode.Read)){
            foreach(var item in zip.Entries){
                if(item.FullName!=item.Name)throw new InvalidDataException();
                item.ExtractToFile(Path.Combine(home,item.Name),true);
            }
        }
    }
    static string Python(bool ready){
        string test=ready?"import tkinter,numpy,PIL,whisper,torch":"import tkinter,venv";
        string standard=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile),@"AppData\Local");
        string[] candidates={Path.Combine(home,"env","Scripts","python.exe"),
            Path.Combine(standard,@"Programs\Python\Python313\python.exe"),
            Path.Combine(standard,@"Programs\Python\Python312\python.exe"),
            Path.Combine(standard,@"Programs\Python\Python311\python.exe"),"python.exe"};
        foreach(string candidate in candidates) {
            if(candidate!="python.exe"&&!File.Exists(candidate))continue;
            if(Run(candidate,"-c "+Quote("import sys;assert (3,11)<=sys.version_info[:2]<=(3,13);"+test),true))return candidate;
        }
        return null;
    }
    static bool Offer(string id,string display){
        if(!Yes("Crafter needs "+display+". Install it through Windows Package Manager now? You can decline and install it yourself."))return false;
        bool ok=Run("winget.exe","install --exact --id "+id+" --source winget",false);
        if(ok){
            string user=Environment.GetEnvironmentVariable("Path",EnvironmentVariableTarget.User);
            string machine=Environment.GetEnvironmentVariable("Path",EnvironmentVariableTarget.Machine);
            Environment.SetEnvironmentVariable("Path",Environment.GetEnvironmentVariable("Path")+";"+user+";"+machine);
        }
        return ok;
    }
    [STAThread] static int Main(string[] args) {
        bool test=args.Length==1&&args[0]=="--check";
        try{
            if(test)home=Path.Combine(Path.GetTempPath(),"Crafter-check-"+Guid.NewGuid());
            else if(!Yes("Install Crafter 0.3 for your account and create a Start menu shortcut?\n\nClose any previous version first. Requires Python 3.11–3.13 and FFmpeg. First use of voice may download Whisper base."))return 0;
            Extract();
            if(!test && (!Run("ffmpeg.exe","-version",true)||!Run("ffprobe.exe","-version",true)))
                Offer("Gyan.FFmpeg","FFmpeg and ffprobe");
            if(!Run("ffmpeg.exe","-version",true)||!Run("ffprobe.exe","-version",true))
                throw new Exception("Install FFmpeg including ffprobe, add its bin directory to PATH and rerun setup.");
            string python=Python(true);
            if(python==null){
                string basePy=Python(false);
                if(!test&&basePy==null&&Offer("Python.Python.3.13","Python 3.13"))basePy=Python(false);
                if(basePy==null)throw new Exception("Install 64-bit Python 3.11–3.13 with Tk and pip from python.org and rerun setup.");
                if(test||!Yes("Download Python dependencies including PyTorch and Whisper from PyPI? This may take several minutes and more than 1 GB."))return 2;
                python=Path.Combine(home,"env","Scripts","python.exe");
                if((!File.Exists(python)&&!Run(basePy,"-m venv env",false))||!Run(python,"-m pip install -r requirements.txt",false))
                    throw new Exception("Dependency installation failed. Check connectivity and free disk space, then rerun setup.");
            }
            if(!Run(python,"-c "+Quote("import crafter,studio,scene,voice; import tkinter as t;r=t.Tk();r.withdraw();a=crafter.App(r);a.picker();r.update_idletasks();r.destroy()"),true))
                throw new Exception("The studio startup test failed. Check the Python installation.");
            if(test)return 0;
            dynamic shell=Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
            string shortcut=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Programs),"Crafter.lnk");
            dynamic link=shell.CreateShortcut(shortcut);
            if(Path.IsPathRooted(python)) link.TargetPath=Path.Combine(Path.GetDirectoryName(python),"pythonw.exe");
            else{
                Run(python,"-c "+Quote("import sys,pathlib;pathlib.Path('runtime.txt').write_text(sys.executable,encoding='utf8')"),true);
                link.TargetPath=Path.Combine(Path.GetDirectoryName(File.ReadAllText(Path.Combine(home,"runtime.txt"))),"pythonw.exe");
            }
            link.Arguments=Quote(Path.Combine(home,"crafter.py"));
            link.WorkingDirectory=home;
            link.Save();
            if(Yes("Start Crafter minimized when you sign in to Windows? Recognized editors will trigger an optional voice prompt. You can remove Crafter from Startup later.")){
                dynamic startup=shell.CreateShortcut(Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Startup),"Crafter Watch.lnk"));
                startup.TargetPath=link.TargetPath;
                startup.Arguments=link.Arguments+" --watch";
                startup.WorkingDirectory=home;
                startup.Save();
            }
            if(Yes("Installed. Open Crafter now?"))Process.Start(shortcut);
            return 0;
        }catch(Exception e){if(test)File.WriteAllText(Path.Combine(Path.GetTempPath(),"crafter-check-error.txt"),e.ToString());else MessageBox.Show(e.Message,"Crafter setup");return 1;}
    }
}


