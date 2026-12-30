package io.github.vineethjr.crafter;

public class LiveCommandsTest {
    static void expect(String actual,String expected){
        if(!java.util.Objects.equals(actual,expected))throw new AssertionError(actual+" != "+expected);
    }
    public static void main(String[] args){
        expect(LiveCommands.parse("Hey Crafter, split here!"),"Split");
        expect(LiveCommands.parse("Please play the video"),"Play");
        expect(LiveCommands.parse("undo that"),"Undo");
        expect(LiveCommands.parse("show me the available overlays"),"Overlay");
        expect(LiveCommands.parse("make it nine by sixteen"),"Vertical");
        expect(LiveCommands.parse("stop listening"),"Stop");
        expect(LiveCommands.id("example:id/btnSplit"),"Split");
        expect(LiveCommands.id("example:id/iv_undo"),"Undo");
        expect(LiveCommands.label("9:16"),"Vertical");
        expect(LiveCommands.label("Split Clip"),"Split");
        for(String s:new String[]{"delete","don't split here","split at 9 seconds","do not undo","share video","export","buy","split and delete","send","undo twice","stop",""}){
            expect(LiveCommands.parse(s),null);
        }
        System.out.println("22 command and label checks passed");
    }
}
