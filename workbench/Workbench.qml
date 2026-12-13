import "curves.js" as Curves
import QtQuick
import QtQuick.Dialogs
import SceneHubTools 1.0

Item {
    id: workbench
    required property bool authorized
    visible: false
    PreviewRunner { id: runner }
    property var preset: null
    property real textTop: 0
    property bool wide: false
    property bool homeDeck: false
    // Keep only the last resolved edit list of each kind. Reuse the runner's
    // own verified result, never a file path supplied by a web client.
    property var instantPlan: null
    property var livePlan: null
    function clearReels() {
        instantPlan = null
        livePlan = null
    }
    function resolveReel(request, isLive) {
        const last = isLive ? livePlan : instantPlan
        if (last && last.request === request && Date.now() < last.until)
            return last.result
        const result = isLive ? runner.libraryStore(request) : runner.playlist(request)
        if (result && result.length + request.length <= 1048576) {
            const entry = {request: request, result: result, until: Date.now() + 60000}
            if (isLive) livePlan = entry
            else instantPlan = entry
        }
        return result
    }
    LiveReel {
        id: live
        visible: false
        FramePlane { id: planeA; anchors.fill: parent; visible:false; layer.enabled:true; layer.textureSize: textureSize }
        FramePlane { id: planeB; anchors.fill: parent; visible:false; layer.enabled:true; layer.textureSize: textureSize }
        FramePlane { id: planeM; anchors.fill: parent; visible:false; layer.enabled:true; layer.textureSize: textureSize }
        
        ShaderEffect {
            anchors.fill: parent
            property variant deckA: planeA
            property variant deckB: planeB
            property variant maskSource: planeM
            property vector4d params: live.mixState
            property real showcase: workbench.homeDeck ? (workbench.wide ? 2 : 1) : 0
            property real captionTop: workbench.textTop
            property vector2d aspect: live.ratios
            property var values: params.z===12 ? Curves.evaluate(workbench.preset,params.y) : null
            function vec(a){return Qt.vector4d(a[0],a[1],a[2],a[3])}
            property vector4d trA: values ? vec(values[0]) : Qt.vector4d(0,0,0,0)
            property vector4d trB: values ? vec(values[1]) : Qt.vector4d(0,0,0,0)
            property vector4d weights: values ? vec(values[2]) : Qt.vector4d(0,0,0,0)
            property vector4d fx: values ? vec(values[3]) : Qt.vector4d(0,0,0,0)
            property vector4d style: values ? vec(values[4]) : Qt.vector4d(0,0,0,0)
            property vector4d extra: values ? vec(values[5]) : Qt.vector4d(0,0,0,0)
            fragmentShader: Qt.resolvedUrl("effects.frag.qsb")
        }
    }
    FileDialog {
        id: source
        title: "Choose a video to preview"
        currentFolder: runner.startFolder()
        nameFilters: ["Video files (*.mp4 *.mkv *.webm *.avi *.mov *.mpg *.mpeg *.wmv *.m4v *.ts)", "All files (*)"]
        onAccepted: if (workbench.authorized) runner.setSource(selectedFile)
    }
    onAuthorizedChanged: if (!authorized) {
        clearReels()
        live.stop();source.close()
        runner.clear()
    }
    function command(action, argument, number) {
        if (!authorized) return {ok: false, error: "Sign in to SceneHub first."}
        switch (action) {
        case "playVersion": { const url=runner.playbackFile(argument==="copy").toString(); if(url)workbench.Window.window.openPickedMedia(url); return {ok:true,url:url} }
        case "liveOpen": {
            const plan=JSON.parse(argument)
            if(plan.op!=="livePlan")return {ok:false}
            homeDeck=!!plan.home; preset=plan.preset||null
            const resolved = homeDeck || plan.matte ? runner.libraryStore(argument) : resolveReel(argument, true)
            const opened = live.open(resolved,planeA,planeB,planeM)
            if (!opened) livePlan = null
            return {ok:opened}
        }
        case "livePlace": if(homeDeck===!!number){
            const coords=JSON.parse(argument)
            wide=!!coords[6];textTop=coords[7]||0
            live.place(JSON.stringify(coords.slice(0,6)))
        } return {ok:true}
        case "liveStop": if(homeDeck===!!number)live.stop(); return {ok:true}
        case "liveControl": {const pair=JSON.parse(argument);const t=live.control(pair[0],pair[1]||0);t.geom=[live.visible,live.x,live.y,live.width,live.height,live.GraphicsInfo.api];return t}
        case "homeChunk": return runner.homeChunk(argument,number)
        case "readAsync": return {id:runner.readAsync(argument)}
        case "readResult": return runner.readResult(argument)
        case "libraryStore": return {payload:runner.libraryStore(argument)}
        case "clearReels": clearReels(); return {ok:true}
        case "playlist": { const u=resolveReel(argument,false); if(u)workbench.Window.window.openPickedMedia(u); return {ok:!!u} }
        case "export": return {ok:true,message:runner.exportCopy(argument)}
        case "choose": source.open(); break
        case "render": return runner.render(argument, number)
        case "cancel": runner.cancel(); break
        case "status": break
        case "read": return runner.readChunk(argument, number)
        default: return {ok: false, error: "Unknown preview command."}
        }
        return runner.status()
    }
}





