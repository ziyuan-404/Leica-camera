from pathlib import Path
import hashlib, json, shlex, subprocess as sp, sys, time

D = Path(__file__).resolve().parent
sys.path.insert(0, str(D.parent/'m10r-awb326-20261101'))
from ui import root, A

KIT = D/'deploy-kit'
UPLOAD = '/data/local/tmp/leica-389'
RECOVERY = '/data/adb/leica-389-recovery'
DEVICE = '16a133e'
O = D/'phone-tests'
O.mkdir(exist_ok=True)

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

def verify_host():
    m = json.loads((D/'module-receipt389.json').read_text())
    k = json.loads((D/'kit-receipt389.json').read_text())
    r = json.loads((D/'audit389-full.json').read_text())
    assert m['status'] == 'PASS_HOST_FOUR4060_389_MODULE' and m['candidateVersion'] == 389
    assert m['candidateTreeSHA256'] == 'bf0ca80cc4c23b3d85fc43b313d8f25a19bc83a5320094dd713323c8cd39181d'
    assert r['status'] == 'PASS_FULL_TRANSACTION_CONTROLFLOW'
    assert r['baseline'] == 387 and r['candidate'] == 389
    assert r['actualRecoveryDirectory'] == RECOVERY and r['uploadDirectory'] == UPLOAD
    assert sha(KIT/'389-switch.sh') == r['scriptSHA256'] == k['switchScriptSHA256']
    for name, digest in k['files'].items(): assert sha(KIT/name) == digest
    assert set(k['files']) == {'389-switch.sh','389-delta.tar','389-restore.tar'}
    assert m['apkSHA256'] == '9d8261372bedd38d321e6ab0e7297e8f3b0b5f14876bb0925c6f9a825adc3903'
    m['newApkSHA256'] = m['apkSHA256']
    return m

def switch(action):
    p = sp.run(A+['shell','su -c '+shlex.quote('sh '+UPLOAD+'/389-switch.sh '+action+' '+DEVICE)],capture_output=True,text=True)
    (O/('389-'+action+'.log')).write_text(p.stdout+p.stderr)
    print(action,p.returncode,p.stdout,p.stderr,flush=True)
    if p.returncode: raise RuntimeError('389 transaction '+action+' failed')

def ready(code):
    end = time.monotonic()+180
    previous = ''
    opened = False
    while time.monotonic()<end:
        status = root('cat /data/adb/leica-camera-runtime/status').strip()
        if status != previous: print(status,flush=True);previous=status
        if status.startswith('ready:') and status.endswith(':0.'+str(code)):
            assert root('pidof vendor.qti.camera.provider-service_64').strip() == status.split(':')[1]
            return status
        if status.startswith(('failed:','disabled:','unsupported:')): raise RuntimeError(status)
        if status == 'waiting-unlock':
            root('input keyevent 224; input keyevent 82; input swipe 700 2200 700 500 250')
        if status.startswith('waiting-camera:') and not opened:
            root('am force-stop com.android.camera; am start -n com.android.camera/.Camera')
            opened = True
        time.sleep(1)
    raise RuntimeError('runtime timeout '+previous)

def wait_failed_session_cleanup():
    end = time.monotonic()+60
    while time.monotonic()<end:
        rows = root('ps -A -o PID,ARGS').splitlines()
        active = any('/data/adb/modules/leica_camera_nezha28/session.sh' in row.split()[1:]
                     for row in rows)
        if not active: return
        time.sleep(1)
    raise RuntimeError('Owned session cleanup still active; leave its provider cleanup intact')

if __name__ == '__main__':
    m = verify_host()
    before = root('cat /data/adb/leica-camera-runtime/status').strip()
    assert before.startswith('ready:') and before.endswith(':0.387')
    assert root('getprop ro.build.version.incremental').strip() == 'OS4.0.6.0.XBLCNXM'
    assert root('getprop ro.serialno').strip() == DEVICE
    assert root('getenforce').strip() == 'Enforcing'
    assert root('test ! -e '+RECOVERY+' && echo absent').strip() == 'absent'
    root('mkdir '+UPLOAD+'; chmod 700 '+UPLOAD+'; chown 2000:2000 '+UPLOAD)
    for name in ['389-switch.sh','389-delta.tar','389-restore.tar']:
        sp.run(A+['push',str(KIT/name),UPLOAD+'/'+name],check=True)
        assert root('sha256sum '+UPLOAD+'/'+name).split()[0] == sha(KIT/name)
    f = (O/'389-bootstrap.log').open('w')
    log = sp.Popen(A+['logcat','-T','1','-v','epoch','LeicaFlavor:I','LeicaDsacStorage:I','LegendRequestTrace:I','LegendSetMetaTrace:I','LeicaNativeEvents:I','MiAlgoEngine:W','libc:F','*:S'],stdout=f,stderr=sp.DEVNULL)
    original_log = root('getprop persist.vendor.camera.mivi.loglevel').strip()
    assert original_log == ''
    try:
        root('setprop persist.vendor.camera.mivi.loglevel 3')
        switch('apply')
        root('input keyevent 224; input keyevent 82; input swipe 700 2200 700 500 250')
        status = ready(389)
        state = root('dumpsys package com.kobbin.leicaflavor')
        assert 'versionCode=389 ' in state and 'versionName=0.389' in state
        apk_path = root('pm path com.kobbin.leicaflavor').strip().removeprefix('package:')
        assert root('sha256sum '+shlex.quote(apk_path)).split()[0] == m['newApkSHA256']
        assert root('test -f '+RECOVERY+'/backup-complete && echo complete').strip() == 'complete'
        (O/'389-install-ready.json').write_text(json.dumps({'runtime':status,'apkSHA256':m['newApkSHA256'],'recoveryDirectory':RECOVERY,'before':before,'Enforcing':True,'locked':False,'releaseZip':False},indent=2)+'\n')
    except Exception:
        if root('test -f '+RECOVERY+'/backup-complete && echo complete || true').strip() == 'complete':
            wait_failed_session_cleanup()
            switch('restore')
            ready(387)
        raise
    finally:
        root("setprop persist.vendor.camera.mivi.loglevel ''")
        restored = root('getprop persist.vendor.camera.mivi.loglevel').strip() == ''
        (O/'389-loglevel-restored.json').write_text(json.dumps({'before':original_log,'requested':'3','restored':restored})+'\n')
        log.terminate()
        try: log.wait(timeout=5)
        except sp.TimeoutExpired: log.kill();log.wait()
        f.close()
