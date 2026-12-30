(function(cmd){
    var op=cmd[0], x=cmd[1], c=app.project.activeItem;
    if (!(c instanceof CompItem)) { alert("Crafter: Open a composition."); return; }
    app.beginUndoGroup("Crafter "+op);
    try {
        var layer=c.selectedLayers[0], copy, text, pos, w, h, i;
        if (op==="cut" || op==="instance" || op==="grade") {
            if (!layer || layer.locked) throw Error("Select one unlocked layer first.");
        }
        if (op==="cut") {
            if (x<=layer.inPoint || x>=layer.outPoint) throw Error("Cut outside layer.");
            copy=layer.duplicate(); copy.inPoint=x; layer.outPoint=x;
        } else if(op==="instance") layer.duplicate();
        else if(op==="trim") {
            if (x>c.duration) throw Error("Trim exceeds composition.");
            c.duration=x;
        } else if(op==="ratio") {
            w=c.width; h=c.height;
            c.width=Math.round(h*x/2)*2;
            for (i=1;i<=c.numLayers;i++){
                layer=c.layer(i);
                if(layer.parent || layer.locked) continue;
                pos=layer.property("ADBE Transform Group").property("ADBE Position");
                if(!pos || pos.isTimeVarying || pos.dimensionsSeparated) continue;
                var v=pos.value; v[0]+=(c.width-w)/2; pos.setValue(v);
            }
        } else if(op==="title") {
            text=c.layers.addText(x);
            text.inPoint=Math.max(0,c.duration-3);
            var r=text.sourceRectAtTime(text.inPoint,false);
            text.position.setValue([(c.width-r.width)/2-r.left,c.height*0.78]);
        } else if(op==="music") {
            layer=c.layers.add(app.project.importFile(new ImportOptions(new File(x))));
            layer.startTime=0;
        } else if(op==="grade") {
            var fx=layer.property("ADBE Effect Parade").addProperty("ADBE Brightness & Contrast 2");
            fx.property(2).setValue(12);
        } else if(op==="review") {
            alert("Crafter: "+c.numLayers+" layers, "+c.duration+" seconds, "+c.width+" x "+c.height+
                (c.width>c.height?"\nCheck the crop for vertical delivery.":"\nCheck title safe margins."));
        } else if(op==="export") {
            app.project.renderQueue.items.add(c);
            alert("Added to Render Queue. Review output module and destination before rendering.");
        }
    } catch(e) { alert("Crafter: "+e.toString()); }
    finally { app.endUndoGroup(); }
})(/*COMMAND*/);
