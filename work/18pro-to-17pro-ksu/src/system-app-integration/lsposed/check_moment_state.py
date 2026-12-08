#!/usr/bin/env python3
"""Signed state check: changed program and changed expected hashes both fail."""
import hashlib, json, subprocess, tempfile, zipfile
from pathlib import Path

task=Path(__file__).resolve().parents[3]
state=json.loads((task/'evidence/leica-moment-nezha28/resume-20261008/lsposed/build-state.json').read_text())
classes=Path(state['apk']).parent/'classes'
java='/Users/kobbin/.local/jdk/jdk-17.0.2.jdk/Contents/Home/bin/java'
private=task.parents[1]/'sh/.leica-signing/private.pem'
with tempfile.TemporaryDirectory() as name:
    folder=Path(name)
    # Compile the current guard, not the last delivered APK's stale class.
    current=folder/'classes';current.mkdir()
    javac=str(Path(java).with_name('javac'))
    android='/Users/kobbin/.local/android-sdk/platforms/android-34/android.jar'
    subprocess.run([javac,'--release','8','-encoding','UTF-8','-cp',str(classes)+':'+android,'-d',str(current),str(Path(__file__).with_name('P.java'))],check=True,capture_output=True)
    classes=str(current)+':'+str(classes)
    files={'action.sh':b'original tested action\n','Leica-camera-test.apk':b'fixture application'}
    for name,data in files.items():(folder/name).write_bytes(data)
    index=''.join(hashlib.sha256(data).hexdigest()+'  '+name+'\n' for name,data in files.items())
    (folder/'runtime.sha256').write_text(index)
    (folder/'input').write_bytes(b'LCIDX1\n'+index.encode())
    subprocess.run(['openssl','dgst','-sha256','-sign',str(private),'-out',str(folder/'.guard-proof'),str(folder/'input')],check=True,capture_output=True)
    def check():
        return subprocess.run([java,'-cp',str(classes),'com.kobbin.leicaflavor.P','--check',str(folder)],capture_output=True).returncode
    assert check()==0
    (folder/'action.sh').write_bytes(b'changed action\n');assert check()!=0
    (folder/'action.sh').write_bytes(files['action.sh'])
    (folder/'runtime.sha256').write_text(index.replace(hashlib.sha256(files['action.sh']).hexdigest(),'0'*64))
    assert check()!=0
    # A repair must come only from a bundle authenticated by the signed index.
    bundle=folder/'controls.zip'
    with zipfile.ZipFile(bundle,'w') as z:z.writestr('action.sh',files['action.sh'])
    index+=''.join([hashlib.sha256(bundle.read_bytes()).hexdigest()+'  controls.zip\n'])
    (folder/'runtime.sha256').write_text(index)
    (folder/'input').write_bytes(b'LCIDX1\n'+index.encode())
    subprocess.run(['openssl','dgst','-sha256','-sign',str(private),'-out',str(folder/'.guard-proof'),str(folder/'input')],check=True,capture_output=True)
    helper=folder/'Repair.java'
    helper.write_text('package com.kobbin.leicaflavor; public class Repair { public static void main(String[] a)throws Exception { P.repairControls(new java.io.File(a[0])); P.verify(new java.io.File(a[0])); } }')
    javac=str(__import__('pathlib').Path(java).with_name('javac'))
    subprocess.run([javac,'-cp',str(classes),'-d',str(folder),str(helper)],check=True,capture_output=True)
    def repair():return subprocess.run([java,'-cp',str(folder)+':'+str(classes),'com.kobbin.leicaflavor.Repair',str(folder)],capture_output=True).returncode
    (folder/'action.sh').write_bytes(b'root-manager changed script\n')
    assert repair()==0 and (folder/'action.sh').read_bytes()==files['action.sh']
    (folder/'action.sh').write_bytes(b'root-manager changed script\n')
    result=subprocess.run([java,'-cp',str(classes),'com.kobbin.leicaflavor.P','--repair-files',str(folder)],capture_output=True)
    assert result.returncode==0 and (folder/'action.sh').read_bytes()==files['action.sh'],result.stderr
    # A full repair still reaches PackageManager (absent on the host JVM).
    assert subprocess.run([java,'-cp',str(classes),'com.kobbin.leicaflavor.P','--repair',str(folder)],capture_output=True).returncode!=0
    (folder/'action.sh').write_bytes(b'changed again\n');bundle.write_bytes(b'forged bundle')
    assert repair()!=0 and (folder/'action.sh').read_bytes()==b'changed again\n'
    assert subprocess.run([java,'-cp',str(classes),'com.kobbin.leicaflavor.P','--repair-files',str(folder)],capture_output=True).returncode!=0
print('PASS: signed state accepts original, refuses modified program and forged checksum list')
