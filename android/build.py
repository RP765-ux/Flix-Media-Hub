"""Build the standalone APK with Android SDK 35 and JDK 17 on Windows."""
import os, secrets, shutil, subprocess, tempfile, zipfile
from pathlib import Path

ANDROID=Path(__file__).resolve().parent
ROOT=ANDROID.parent
SRC=ANDROID/'app/src/main'
STATIC=ROOT/'web'
TMP=Path(os.environ.get('FLIX_BUILD_DIR', ROOT/'.tmp/android-build'))
TMP.mkdir(parents=True,exist_ok=True)
SDK=os.getenv('ANDROID_SDK_ROOT') or os.getenv('ANDROID_HOME')
SDK=Path(SDK) if SDK else None
JDK=Path(os.getenv('JAVA_HOME') or TMP/'jdk/jdk17.0.21_1')/'bin'
TOOLS=SDK/'build-tools/35.0.0' if SDK else TMP/'tools/android-15'
PLATFORM=(SDK/'platforms' if SDK else TMP/'platform')/'android-35/android.jar'
APK=ROOT/'dist/SHIHARFLIX-Android.apk'
APK.parent.mkdir(exist_ok=True)

def bundle(dest):
    dest.mkdir(parents=True,exist_ok=True)
    files='app.css app.js catalog-health.js enhancement.js fx2.js hls-1.7.3.LICENSE hls-1.7.3.min.js index.html moments.css player-settings.css player-settings.js position-index.js position-links.json qwebchannel.js skins.css movie-cards.css workspace-ui.css workspace-ui.js'
    for name in files.split():
        shutil.copyfile(STATIC/name,dest/name)
    for name in ['android.js','android.css','native-video.js']:
        shutil.copyfile(ANDROID/'web'/name,dest/name)
    import sys
    sys.path.insert(0,str(ROOT))
    from editions import web_edition
    web_edition(dest,'SHIHARFLIX',mobile=True)
    def adapt(file,changes):
        s=(dest/file).read_text('utf-8-sig')
        for old,new in changes:
            if s.count(old)!=1:raise ValueError('Check mobile integration point: '+old)
            s=s.replace(old,new)
        (dest/file).write_text(s,encoding='utf-8',newline='\n')
    adapt('index.html',[
        ('<head>','<head>\n  <script src="/static/android.js"></script>\n  <script src="/static/native-video.js"></script>'),
        ('</body>','  <link rel="stylesheet" href="/static/android.css">\n</body>')])
    # Modify only the APK copy. Reuse the web player, not the PC's native player session.
    adapt('app.js',[
        # A fast swipe can reuse the previous deck before the PC's cleanup timer runs.
        ("if (old !== currentShortsDeck()) { old.pause();", "if (old !== currentShortsDeck() && !old.dataset.androidStream) { old.pause();"),
        # A swipe during a feed refresh can supersede the first clip before it has decoded.
        ("const ready = await prepareShortsDeckSourceFirst(active, state.shorts.items[state.shorts.index], state.shorts.index, generation);",
         """const openingIndex = state.shorts.index;
    const ready = await prepareShortsDeckSourceFirst(active, state.shorts.items[openingIndex], openingIndex, generation);
    if (window.shNativeEnabled && (state.shorts.transitioning || openingIndex !== state.shorts.index || active !== currentShortsDeck())) return;"""),
        ("const selectedMode = mode?.value || 'auto';\n    // Restore a saved manifest",
         """const selectedMode = mode?.value || 'auto';
    if (window.shNativeEnabled && state.shorts.items.length && !state.shorts.transitioning &&
        !currentShortsDeck()?.hasAttribute('src') && !$('#shortsView').hidden) {
      await startShortsPlayback();
      return;
    }
    // Restore a saved manifest"""),
        # During a Smooth clip the current decoder must stay available for the normalized stream.
        ("async function warmNextShortsDeck() {","""async function warmNextShortsDeck() {
    if (window.shNativeEnabled || navigator.deviceMemory<=2 || currentShortsDeck()?.dataset.shortsTranscodedClip==='1') return;"""),
        ("function warmUpcomingCustomPositionClipMedia(queue = state.positionClipPlayback) {",
         "function warmUpcomingCustomPositionClipMedia(queue = state.positionClipPlayback) { if (window.shNativeEnabled) return;"),
        ("const wasPlaying = Boolean(active && !active.paused);",
         """const retry = document.getElementById('phoneSmoothRetry');
    const recovering = Boolean(active?.error || (retry && !retry.hidden));
    const wasPlaying = Boolean(active && (!active.paused || recovering));
    if (retry) retry.hidden=true;"""),
        ("if (!state.shorts.canRestoreFeed) { $('#shortsPlaceholder').hidden = false; return; }",
         """if (!state.shorts.canRestoreFeed) {
        $('#shortsPlaceholder').hidden = false;
        if (!$('#shortsView').hidden && selectedMode==='auto') await refreshShortsFromSettings(true);
        return;
      }"""),
        ("$('#collectionTextFilter').focus({preventScroll:true});",""),
        ("async function getPreferredPlaybackEngine(force = false) {",
         "async function getPreferredPlaybackEngine(force = false) {\n    return 'browser';"),
        ("if (PMC_EMBEDDED_PLAYER && owner && state.movies.length) {","if (owner && state.movies.length) {"),
        ("const native=PMC_EMBEDDED_PLAYER;\n    const req=native?null:indexedDB.open","const native=true;\n    const req=native?null:indexedDB.open"),
        ("async function libraryStore(op,args={}){","""async function libraryStore(op,args={}){
    if(['actorCredits','list','categories','get','category','add','delete'].includes(op))
      return api('/api/mobile/gallery',{method:'POST',body:{op,args}});"""),
        ('Stored on this device for your account.','Stored on your PC for this account.'),
        ("if (state.user.is_admin) await loadUsers();",""),
        ("Administrator · Can create and remove local accounts.","Administrator · Manage accounts on the PC.")])
    # Android's native HLS loader runs outside WebView and cannot resolve the app's
    # private origin. Keep manifest and segment fetches in the packaged HLS.js path.
    app=dest/'app.js'
    code=app.read_text('utf8')
    for kind,count in [('video',3),('media',1),('deck',1)]:
        check=kind+".canPlayType('application/vnd.apple.mpegurl')"
        if code.count(check)!=count:raise ValueError('Review HLS player selection')
        code=code.replace(check,"false /* use HLS.js in Android */")
    app.write_text(code,encoding='utf-8',newline='\n')

def run(*args,env=None):
    subprocess.run([str(a) for a in args],check=True,env=env)

def sign(work):
    folder=Path(os.environ['LOCALAPPDATA'])/'SceneHubAndroidBuild'
    folder.mkdir(exist_ok=True)
    key=folder/'scenehub.p12'
    secret=folder/'signing-pass'
    if not key.exists() and not secret.exists():
        with secret.open('x',encoding='ascii') as f:f.write(secrets.token_urlsafe(36))
    env={**os.environ,'SCENEHUB_KEY_PASS':secret.read_text('ascii').strip()}
    if not key.exists():
        run(JDK/'keytool.exe','-genkeypair','-keystore',key,'-storetype','PKCS12','-alias','scenehub',
            '-keyalg','RSA','-keysize','3072','-validity','10000','-dname','CN=SceneHub Local',
            '-storepass:env','SCENEHUB_KEY_PASS',env=env)
    signer=TOOLS/'lib/apksigner.jar'
    out=work/'SceneHub.apk'
    run(JDK/'java.exe','-jar',signer,'sign','--ks',key,'--ks-key-alias','scenehub','--ks-pass','env:SCENEHUB_KEY_PASS',
        '--v4-signing-enabled','false','--out',out,work/'aligned.apk',env=env)
    run(JDK/'java.exe','-jar',signer,'verify','--verbose','--print-certs',out)
    run(TOOLS/'zipalign.exe','-c','4',out)
    out.replace(APK)

def build(work):
    bundle(work/'assets/static')
    aapt=TOOLS/'aapt2.exe'
    res=work/'res'
    (res/'drawable-nodpi').mkdir(parents=True)
    shutil.copyfile(work/'launcher.png',res/'drawable-nodpi/flix.png')
    run(aapt,'compile','--dir',res,'-o',work/'res.zip')
    apk=work/'unsigned.apk'
    resources=work/'resources.apk'
    run(aapt,'link','-I',PLATFORM,'--manifest',SRC/'AndroidManifest.xml','-A',work/'assets','-o',resources,work/'res.zip')
    classes=work/'classes'
    classes.mkdir()
    dex=work/'dex'
    dex.mkdir()
    run(JDK/'javac.exe','-encoding','UTF-8','-source','8','-target','8','-bootclasspath',
        str(PLATFORM)+os.pathsep+str(TOOLS/'core-lambda-stubs.jar'),'-d',classes,*sorted((SRC/'java').rglob('*.java')))
    with zipfile.ZipFile(work/'classes.jar','w') as jar:
        for f in classes.rglob('*.class'):jar.write(f,f.relative_to(classes))
    run(JDK/'java.exe','-cp',TOOLS/'lib/d8.jar','com.android.tools.r8.D8','--min-api','33','--lib',PLATFORM,
        '--output',dex,work/'classes.jar')
    with zipfile.ZipFile(resources) as source,zipfile.ZipFile(apk,'w') as archive:
        for entry in source.infolist():
            archive.writestr(entry.filename,source.read(entry),compress_type=entry.compress_type)
        archive.write(dex/'classes.dex','classes.dex')
    run(TOOLS/'zipalign.exe','-f','4',apk,work/'aligned.apk')
    sign(work)
    print(APK)

if __name__=='__main__':
    with tempfile.TemporaryDirectory(dir=TMP) as temp:build(Path(temp))
