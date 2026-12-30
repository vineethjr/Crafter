package io.github.vineethjr.crafter;

import android.app.*;
import android.app.usage.*;
import android.provider.Settings;
import android.os.*;
import android.content.*;
import android.content.pm.*;
import android.graphics.*;
import android.graphics.drawable.GradientDrawable;
import android.media.*;
import android.net.Uri;
import android.provider.MediaStore;
import android.speech.RecognizerIntent;
import android.view.*;
import android.widget.*;
import java.util.*;
import java.util.regex.*;
import java.nio.ByteBuffer;
import java.io.*;
import java.util.concurrent.Executors;
import java.util.concurrent.ExecutorService;

public class MainActivity extends Activity {
    final int bg=0xff10151c, panel=0xff212c39, accent=0xffbafa79, muted=0xffb1c2d5;
    final ExecutorService worker=Executors.newSingleThreadExecutor();
    LinearLayout page,apps;
    TextView status,summary;
    EditText command;
    SharedPreferences prefs;
    Uri source,output;
    long duration,limit;
    Profile ref;
    boolean busy;
    List<long[]> plan=new ArrayList<>();
    final Map<String,String> names=new TreeMap<>();
    final String[] known={"com.lemon.lvoverseas","com.frontrow.vlog","com.camerasideas.instashot",
        "com.nexstreaming.app.kinemasterfree","com.alightcreative.motion","com.wondershare.filmorago",
        "com.adobe.premiererush.videoeditor","com.google.android.apps.photos"};

    int dp(int v){return Math.round(v*getResources().getDisplayMetrics().density);}
    LinearLayout layout(int axis){
        LinearLayout l=new LinearLayout(this); l.setOrientation(axis); l.setGravity(Gravity.CENTER_VERTICAL); return l;
    }
    LinearLayout row(LinearLayout parent){
        LinearLayout r=layout(0); parent.addView(r,-1,-2); return r;
    }
    TextView label(LinearLayout parent,String s,int size,int color){
        TextView v=new TextView(this); v.setText(s); v.setTextColor(color); v.setTextSize(size);
        v.setPadding(0,dp(7),0,dp(7)); parent.addView(v,new LinearLayout.LayoutParams(parent.getOrientation()==0?0:-1,-2,1));return v;
    }
    void button(LinearLayout parent,String title,boolean hot,Runnable action){
        Button b=new Button(this); b.setAllCaps(false); b.setText(title); b.setTextSize(14); b.setTextColor(hot?bg:Color.WHITE);
        GradientDrawable shape=new GradientDrawable();shape.setColor(hot?accent:panel);shape.setCornerRadius(dp(14));
        b.setBackground(shape);b.setPadding(dp(10),0,dp(10),0); b.setMinWidth(dp(46)); b.setMinimumWidth(dp(46));
        LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(parent==apps?-1:-2,dp(49),title.equals("+")||title.equals("Added")?0:1);
        lp.setMargins(0,dp(4),dp(5),dp(4)); parent.addView(b,lp);
        b.setOnClickListener(v->{try{if(busy){Toast.makeText(this,"Finishing the current job",0).show();return;}action.run();}
            catch(Exception e){note(e.getMessage());}});
    }
    void note(String text){status.setText(text==null?"Action unavailable on this phone.":text);}
    public void onCreate(Bundle saved){
        super.onCreate(saved);
        prefs=getSharedPreferences("editors",0);
        getWindow().setStatusBarColor(bg);getWindow().setNavigationBarColor(bg);
        ScrollView sc=new ScrollView(this);sc.setBackgroundColor(bg);page=layout(1);
        sc.setOnApplyWindowInsetsListener((v,in)->{v.setPadding(0,in.getSystemWindowInsetTop(),0,in.getSystemWindowInsetBottom());return in;});
        page.setPadding(dp(18),dp(16),dp(18),dp(36));sc.addView(page);setContentView(sc);
        label(page,"crafter   /   mobile",28,accent).setTypeface(Typeface.DEFAULT_BOLD);
        label(page,"01    YOUR FOOTAGE",12,muted);
        LinearLayout files=row(page);
        button(files,"Add video",true,()->pick(1));button(files,"Reference",false,()->pick(2));
        summary=label(page,"Select a video to start.",16,Color.WHITE);
        status=label(page,"Try “trim to 10 seconds” or “match reference”.",14,muted);
        command=new EditText(this);command.setSingleLine();command.setHint("Type a command");page.addView(command,-1,-2);
        LinearLayout voice=row(page);
        button(voice,"Speak",true,()->{
            Intent i=new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH);
            i.putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL,RecognizerIntent.LANGUAGE_MODEL_FREE_FORM);
            i.putExtra(RecognizerIntent.EXTRA_LANGUAGE,"en-IN");i.putExtra(RecognizerIntent.EXTRA_PREFER_OFFLINE,true);
            try{startActivityForResult(i,3);}catch(ActivityNotFoundException e){note("Speech input unavailable. Type your command.");}
        });
        button(voice,"Run",false,()->doCommand(command.getText().toString()));
        button(voice,"Reset",false,()->doCommand("reset"));
        LinearLayout tools=row(page);
        button(tools,"Match pace",false,()->doCommand("match reference"));
        button(tools,"Export MP4",true,()->doCommand("export"));
        button(tools,"Play",false,()->play());
        label(page,"02    YOUR EDITORS",12,muted);
        label(page,"Tap + for sharing and optional editor alerts. Start alerts to see a notification when you open a connected app.",14,Color.WHITE);
        LinearLayout alerts=row(page);
        button(alerts,"Start alerts",true,this::enableAlerts);
        button(alerts,"Stop alerts",false,()->{stopService(new Intent(this,EditorWatch.class));note("Editor alerts off.");});
        apps=layout(1);page.addView(apps,-1,-2);discover();
        button(row(page),"Share with another app",false,()->send(null));
        label(page,"Local video processing  •  MP4 keyframe cuts\nSpeech uses your phone’s recognition provider, which may use a network. Reference audio stays out of your export.",12,muted);
    }
    static boolean allowed(Context c){
        AppOpsManager ops=c.getSystemService(AppOpsManager.class);
        return ops.unsafeCheckOpNoThrow(AppOpsManager.OPSTR_GET_USAGE_STATS,android.os.Process.myUid(),c.getPackageName())==AppOpsManager.MODE_ALLOWED;
    }
    void enableAlerts(){
        boolean any=false;
        for(String pkg:names.keySet())if(prefs.getBoolean(pkg,false))any=true;
        if(!any){note("Tap + next to at least one editor first.");return;}
        if(Build.VERSION.SDK_INT>=33 && checkSelfPermission("android.permission.POST_NOTIFICATIONS")!=PackageManager.PERMISSION_GRANTED){
            requestPermissions(new String[]{"android.permission.POST_NOTIFICATIONS"},20);return;
        }
        if(!getSystemService(NotificationManager.class).areNotificationsEnabled()){
            note("Enable notifications in Android settings, then try again.");return;
        }
        if(!allowed(this)){
            new AlertDialog.Builder(this).setTitle("Allow editor launch alerts?")
                .setMessage("Usage access lets Crafter see which apps open. While alerts are on, Crafter checks recent launches locally for your selected editors. It stores no usage history. No microphone or screen access is used. Grant access only if you want this. Return and tap Start alerts again.")
                .setNegativeButton("Cancel",null).setPositiveButton("Usage settings",(dialog,which)->{
                    try{startActivity(new Intent(Settings.ACTION_USAGE_ACCESS_SETTINGS,Uri.parse("package:"+getPackageName())));}
                    catch(ActivityNotFoundException e){try{startActivity(new Intent(Settings.ACTION_USAGE_ACCESS_SETTINGS));}catch(Exception ex){note("Usage settings unavailable.");}}
                }).show();
            return;
        }
        startForegroundService(new Intent(this,EditorWatch.class));
        note("Alerts started. Open a connected editor. Tap the notification to return here and choose Speak.");
    }
    public void onRequestPermissionsResult(int id,String[] perms,int[] grants){
        super.onRequestPermissionsResult(id,perms,grants);
        if(id==20 && grants.length>0 && grants[0]==PackageManager.PERMISSION_GRANTED)enableAlerts();
        else if(id==20)note("Alerts need notifications. Editing still works without them.");
    }
    @Override protected void onResume(){super.onResume();if(apps!=null)discover();}

    public static class EditorWatch extends Service {
        static final String RUN="crafter_watch", ASK="crafter_prompts";
        NotificationManager manager;
        Handler handler;
        SharedPreferences selected;
        long since,lastPrompt;
        String current="",prompted="";
        PendingIntent open;
        public IBinder onBind(Intent intent){return null;}
        public void onCreate(){
            super.onCreate();
            manager=getSystemService(NotificationManager.class);
            manager.createNotificationChannel(new NotificationChannel(RUN,"Editor watch status",NotificationManager.IMPORTANCE_LOW));
            manager.createNotificationChannel(new NotificationChannel(ASK,"Editor assistance",NotificationManager.IMPORTANCE_HIGH));
            selected=getSharedPreferences("editors",0);
            int flags=PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_UPDATE_CURRENT;
            open=PendingIntent.getActivity(this,1,new Intent(this,MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP|Intent.FLAG_ACTIVITY_CLEAR_TOP),flags);
            PendingIntent stop=PendingIntent.getService(this,2,new Intent(this,EditorWatch.class).setAction("STOP"),flags);
            Notification n=new Notification.Builder(this,RUN).setSmallIcon(android.R.drawable.ic_menu_edit)
                .setContentTitle("Crafter • Editor alerts on").setContentText("Watching selected editors locally")
                .setContentIntent(open).setOngoing(true).addAction(new Notification.Action.Builder(
                    android.graphics.drawable.Icon.createWithResource(this,android.R.drawable.ic_delete),"Stop",stop).build()).build();
            startForeground(31,n);
            since=System.currentTimeMillis();
            handler=new Handler(Looper.getMainLooper());
            handler.postDelayed(this::poll,1000);
        }
        public int onStartCommand(Intent i,int flags,int id){
            if(i!=null && "STOP".equals(i.getAction()))stopSelf();
            return START_NOT_STICKY;
        }
        void poll(){
            try{
                if(!allowed(this)||!manager.areNotificationsEnabled()){stopSelf();return;}
                long now=System.currentTimeMillis();
                if(getSystemService(PowerManager.class).isInteractive()){
                    UsageEvents events=getSystemService(UsageStatsManager.class).queryEvents(Math.max(since,now-4000),now);
                    UsageEvents.Event event=new UsageEvents.Event();
                    String active=null;
                    while(events!=null && events.hasNextEvent()){
                        events.getNextEvent(event);
                        if(event.getEventType()==UsageEvents.Event.ACTIVITY_RESUMED)active=event.getPackageName();
                    }
                    if(active!=null && !active.equals(current)){
                        current=active;
                        if(selected.getBoolean(active,false) && (!active.equals(prompted)||now-lastPrompt>15000)){
                            String label=getPackageManager().getApplicationLabel(getPackageManager().getApplicationInfo(active,0)).toString();
                            manager.notify(32,new Notification.Builder(this,ASK).setSmallIcon(android.R.drawable.ic_menu_edit)
                                .setContentTitle(label+" • Do you need me to assist?").setContentText("Open Crafter for voice commands")
                                .setContentIntent(open).setAutoCancel(true).setTimeoutAfter(30000).build());
                            prompted=active;lastPrompt=now;
                        }
                    }
                }
                since=now;
            }catch(SecurityException ex){stopSelf();return;}
            catch(PackageManager.NameNotFoundException ignored){}
            handler.postDelayed(this::poll,1250);
        }
        public void onDestroy(){
            handler.removeCallbacksAndMessages(null);
            manager.cancel(32);stopForeground(STOP_FOREGROUND_REMOVE);super.onDestroy();
        }
    }

    void discover(){
        PackageManager pm=getPackageManager();names.clear();
        Set<String> packages=new HashSet<>(Arrays.asList(known));
        for(ResolveInfo r:pm.queryIntentActivities(new Intent(Intent.ACTION_EDIT).setType("video/*"),0))
            packages.add(r.activityInfo.packageName);
        for(String p:packages)try{ApplicationInfo a=pm.getApplicationInfo(p,0);if(a.enabled)names.put(p,pm.getApplicationLabel(a).toString());}
            catch(PackageManager.NameNotFoundException ignored){}
        apps.removeAllViews();
        if(names.isEmpty())label(apps,"No supported editors detected. Use the share menu below.",14,muted);
        for(String pkg:names.keySet()){
            LinearLayout line=row(apps);label(line,names.get(pkg),15,Color.WHITE);
            boolean linked=prefs.getBoolean(pkg,false);
            if(linked)button(line,"Send",false,()->send(pkg));
            button(line,linked?"Added":"+",!linked,()->{prefs.edit().putBoolean(pkg,!linked).apply();discover();});
        }
    }
    void pick(int id){startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("video/*"),id);}
    void send(String pkg){
        if(output==null){note("Export a video before sharing.");return;}
        Intent share=new Intent(Intent.ACTION_SEND).setType("video/mp4").putExtra(Intent.EXTRA_STREAM,output);
        share.setClipData(ClipData.newRawUri("Crafter",output));share.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
        if(pkg==null){startActivity(Intent.createChooser(share,"Send your edit"));return;}
        share.setPackage(pkg);
        try{startActivity(share);}catch(ActivityNotFoundException e){
            try{startActivity(new Intent(Intent.ACTION_EDIT).setDataAndType(output,"video/mp4").setPackage(pkg).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION));}
            catch(ActivityNotFoundException ex){note("Open Movies/Crafter inside your editor. It does not accept direct shares.");}
        }
    }
    void play(){
        if(output==null){note("Export first to preview the actual cuts.");return;}
        startActivity(new Intent(Intent.ACTION_VIEW).setDataAndType(output,"video/mp4").addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION));
    }
    interface Task{Runnable run() throws Exception;}
    void job(String message,Task task){
        busy=true;note(message);
        worker.execute(()->{
            try{Runnable done=task.run();runOnUiThread(()->{busy=false;if(!isDestroyed())done.run();});}
            catch(Exception e){runOnUiThread(()->{busy=false;note("Could not finish. "+e.getMessage());});}
        });
    }
    protected void onDestroy(){worker.shutdown();super.onDestroy();}
    protected void onActivityResult(int code,int result,Intent data){
        super.onActivityResult(code,result,data);if(result!=RESULT_OK||data==null)return;
        if(code==3){
            ArrayList<String> list=data.getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS);
            if(list!=null&&!list.isEmpty()){command.setText(list.get(0));doCommand(list.get(0));}return;
        }
        Uri u=data.getData();if(u==null)return;
        if(code==1||code==2)job("Reading video…",()->{
            Profile p=read(u,code==2);
            return ()->{if(code==1){source=u;duration=p.duration;reset();note("Ready. Try “trim to 10 seconds”.");}
                else{ref=p;note("Reference • "+p.shots.size()+" estimated shots. Tap Match pace.");}};
        });
    }
    static class Profile{long duration;List<Long> shots=new ArrayList<>();}
    Profile read(Uri uri,boolean analyze)throws Exception{
        MediaMetadataRetriever r=new MediaMetadataRetriever();
        try{
            r.setDataSource(this,uri);Profile p=new Profile();
            p.duration=Long.parseLong(r.extractMetadata(MediaMetadataRetriever.METADATA_KEY_DURATION))*1000;
            if(p.duration<=0)throw new IOException("Missing duration.");
            if(!analyze)return p;
            long end=Math.min(60000000,p.duration),last=0;int[] old=null;
            for(long t=0;t<end;t+=500000){
                Bitmap b=r.getScaledFrameAtTime(t,MediaMetadataRetriever.OPTION_CLOSEST,48,48);
                if(b==null)continue;
                int[] pix=new int[b.getWidth()*b.getHeight()];b.getPixels(pix,0,b.getWidth(),0,0,b.getWidth(),b.getHeight());b.recycle();
                if(old!=null&&old.length==pix.length){
                    long delta=0;
                    for(int i=0;i<pix.length;i++)delta+=Math.abs(Color.green(pix[i])-Color.green(old[i]));
                    if(delta>pix.length*36L&&t-last>=1000000&&end-t>=1000000){p.shots.add(t-last);last=t;}
                }
                old=pix;
            }
            p.shots.add(end-last);return p;
        }finally{r.release();}
    }
    void reset(){plan.clear();plan.add(new long[]{0,duration});limit=duration;update();}
    void update(){
        output=null;summary.setText(String.format(Locale.US,"%.1f s   /   %d sections   •   original resolution",limit/1e6,plan.size()));
    }
    void doCommand(String raw){
        String s=raw.toLowerCase(Locale.ROOT).trim().replaceAll("[.!?]+$","");
        if(s.contains("don't")||s.contains("not ")||s.contains("cancel")){note("Skipped.");return;}
        if(s.contains("add video")){pick(1);return;}
        if(s.contains("add reference")){pick(2);return;}
        if(source==null){note("Select footage first.");return;}
        if(s.contains("reset")||s.contains("undo")){reset();note("Original footage restored.");return;}
        if(s.contains("export")||s.contains("save video")){
            job("Saving to Movies/Crafter…",()->{Uri u=export();return ()->{output=u;note("Saved. Play to check keyframe timing before sharing.");};});return;
        }
        if(s.contains("play")||s.contains("preview")){play();return;}
        if(s.contains("share")){send(null);return;}
        if(s.contains("reference")||s.contains("match pace")){
            if(ref==null){note("Select a reference first.");return;}
            limit=Math.min(duration,ref.duration);limit=Math.min(limit,60000000);
            long total=0;plan.clear();
            for(long d:ref.shots){
                d=Math.min(d,limit-total);if(d<=0)break;
                long start=(long)((duration-limit)*((total+d/2.0)/limit))+total;
                plan.add(new long[]{start,start+d});total+=d;
            }
            update();note("Pacing draft from your original. Cuts snap to sync frames. Check the export.");return;
        }
        String[] numbers={"zero","one","two","three","four","five","six","seven","eight","nine","ten"};
        for(int i=0;i<numbers.length;i++)s=s.replaceAll("\\b"+numbers[i]+"\\b",""+i);
        s=s.replace("thirty","30").replace("twenty","20").replace("fifteen","15").replace("ninth","9");
        Matcher m=Pattern.compile("(\\d+(?:\\.\\d+)?)").matcher(s);
        if((s.contains("trim")||s.contains("keep")||s.contains("cut"))&&m.find()&&!s.contains("minute")){
            long d=(long)(Double.parseDouble(m.group())*1000000);
            if(d<=0||d>duration){note("Choose a time inside your source.");return;}
            plan.clear();boolean tail=s.contains("last")||s.contains("from");
            long start=tail?(s.contains("last")?duration-d:d):0, end=tail?duration:d;
            if(start==end){reset();note("Empty selection. Original restored.");return;}
            plan.add(new long[]{start,end});limit=end-start;update();note("Selection ready. Export to save a new file.");return;
        }
        note("Try “keep last 5 seconds”, “match reference”, “reset”, “export” or “share”.");
    }

    Uri export()throws Exception{
        ContentValues v=new ContentValues();v.put(MediaStore.Video.Media.DISPLAY_NAME,"Crafter-"+System.currentTimeMillis()+".mp4");
        v.put(MediaStore.Video.Media.MIME_TYPE,"video/mp4");v.put(MediaStore.Video.Media.RELATIVE_PATH,"Movies/Crafter");
        v.put(MediaStore.Video.Media.IS_PENDING,1);ContentResolver cr=getContentResolver();
        Uri dest=cr.insert(MediaStore.Video.Media.EXTERNAL_CONTENT_URI,v);
        if(dest==null)throw new IOException("No output storage.");
        try{
            try(ParcelFileDescriptor fd=cr.openFileDescriptor(dest,"rw")){
                MediaExtractor ex=new MediaExtractor();MediaMuxer mux=new MediaMuxer(fd.getFileDescriptor(),MediaMuxer.OutputFormat.MUXER_OUTPUT_MPEG_4);
                try{
                    ex.setDataSource(this,source,null);
                    int video=-1,audio=-1;int[] ids=new int[ex.getTrackCount()];
                    for(int i=0;i<ids.length;i++){
                        MediaFormat f=ex.getTrackFormat(i);String mime=f.getString(MediaFormat.KEY_MIME);
                        if(video<0&&mime.startsWith("video/")){
                            video=i;if(f.containsKey(MediaFormat.KEY_ROTATION))mux.setOrientationHint(f.getInteger(MediaFormat.KEY_ROTATION));
                        }else if(audio<0&&mime.startsWith("audio/"))audio=i;else continue;
                        ids[i]=mux.addTrack(f);
                    }
                    if(video<0)throw new IOException("No video stream.");
                    mux.start();ByteBuffer buf=ByteBuffer.allocateDirect(8*1024*1024);
                    MediaCodec.BufferInfo info=new MediaCodec.BufferInfo();long offset=0,prior=-1;
                    for(long[] interval:plan){
                        ex.selectTrack(video);ex.seekTo(interval[0],MediaExtractor.SEEK_TO_PREVIOUS_SYNC);
                        long first=ex.getSampleTime();
                        if(first<0||first<=prior)throw new IOException("Keyframes too far apart. Use a longer shot or desktop.");
                        long end=Math.min(duration,first+interval[1]-interval[0]);
                        if(audio>=0){ex.selectTrack(audio);ex.seekTo(first,MediaExtractor.SEEK_TO_PREVIOUS_SYNC);}
                        boolean wrote=false;long maxTime=first;
                        while(ex.getSampleTrackIndex()>=0){
                            int track=ex.getSampleTrackIndex();long t=ex.getSampleTime();if(t>=end)break;
                            if(t>=first){
                                if(ex.getSampleSize()>buf.capacity())throw new IOException("Frame too large. Try a smaller source.");
                                if((ex.getSampleFlags()&MediaExtractor.SAMPLE_FLAG_ENCRYPTED)!=0)throw new IOException("Protected video cannot be edited.");
                                int size=ex.readSampleData(buf,0);if(size<0)break;
                                boolean sync=(ex.getSampleFlags()&MediaExtractor.SAMPLE_FLAG_SYNC)!=0;
                                if(track==video){if(!wrote&&!sync)throw new IOException("No sync frame.");wrote=true;}
                                info.set(0,size,offset+t-first,sync?MediaCodec.BUFFER_FLAG_KEY_FRAME:0);
                                mux.writeSampleData(ids[track],buf,info);maxTime=Math.max(t,maxTime);
                            }
                            if(!ex.advance())break;
                        }
                        if(!wrote)throw new IOException("Empty section.");
                        prior=maxTime;offset+=end-first;ex.unselectTrack(video);if(audio>=0)ex.unselectTrack(audio);
                    }
                    mux.stop();
                }finally{ex.release();mux.release();}
            }
            v.clear();v.put(MediaStore.Video.Media.IS_PENDING,0);if(cr.update(dest,v,null,null)!=1)throw new IOException("Could not publish video.");
            return dest;
        }catch(Exception e){cr.delete(dest,null,null);throw e;}
    }
}
