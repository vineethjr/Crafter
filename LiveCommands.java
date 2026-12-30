package io.github.vineethjr.crafter;
import java.util.*;

final class LiveCommands {
    static final Map<String,String> names=new LinkedHashMap<>();
    static final Map<String,String> phrases=new HashMap<>();
    static void add(String action,String labels,String spoken){
        for(String label:labels.split("\\|")) names.put(label,action);
        for(String phrase:spoken.split("\\|")) phrases.put(phrase,action);
    }
    static {
        add("Play","play|play video|play preview|play button","play|play video|play the video|start playback|play cheyyu");
        add("Pause","pause|pause video|pause preview|pause button","pause|pause video|pause the video|stop playback");
        add("Split","split|split clip|split video|split layer|split at playhead|split at current time","split|split here|split clip|split layer|split the clip|cut here|cut the video here|split at playhead|cut cheyyu");
        add("Undo","undo|undo button|undo last action","undo|undo that|undo last action");
        add("Redo","redo|redo button","redo|redo that");
        add("Trim","trim|precut|pre cut|trim video|trim clip","trim|open trim|show trim|open precut");
        add("Text","text|add text|text tool","text|add text|open text");
        add("Music","music|audio|add music","music|open music|add music|open audio");
        add("Filters","filter|filters|video filters","filter|filters|show filters|open filters");
        add("Effects","effect|effects|video effects","effects|show effects|open effects");
        add("Overlay","overlay|overlays|pip|picture in picture","overlay|overlays|show overlays|open overlays|open overlay|show me the available overlays");
        add("Canvas","canvas|ratio|aspect ratio|format","canvas|open canvas|aspect ratio|open ratio");
        add("Vertical","9 16|9x16|9 by 16","9 16|nine by sixteen|make it 9 16|make it nine by sixteen|vertical");
        add("Speed","speed|playback speed","speed|open speed");
        add("Crop","crop|crop video","crop|open crop");
        add("Volume","volume|adjust volume","volume|open volume");
        add("Adjust","adjust|adjustments|color adjustment","adjust|open adjust|open adjustments");
        add("Stickers","sticker|stickers","stickers|show stickers");
        add("Controls","","help|show controls|what can i say");
        add("Stop","","stop listening|stop crafter|close crafter");
    }
    static String clean(CharSequence raw){
        if(raw==null || raw.length()>96)return "";
        return raw.toString().toLowerCase(Locale.ROOT).replaceAll("[^\\p{L}\\p{N}]+"," ").trim();
    }
    static String parse(String raw){
        return phrases.get(clean(raw).replaceFirst("^(?:hey )?crafter ","").replaceFirst("^please ",""));
    }
    static String label(CharSequence name){return names.get(clean(name));}
    static String id(String resource){
        if(resource==null)return null;
        String key=resource.substring(resource.lastIndexOf('/')+1).replaceAll("([a-z])([A-Z])","$1 $2");
        return names.get(clean(key).replaceFirst("^(btn|button|iv|tv|img|image|action|tool|menu|icon|ll|layout) ","").replaceFirst(" (btn|button|image|icon|layout)$",""));
    }
}
