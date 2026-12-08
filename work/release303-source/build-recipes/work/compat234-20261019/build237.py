#!/usr/bin/env python3
"""Build a small API-only LSPosed Camera adapter; never re-sign the original Camera."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import zipfile
import base64
from local_only_variant import apply_local_only_variant

SRC=Path('/Volumes/d/18pm_camera/work/compat234-20261019/app-src233')
TASK=Path('/Volumes/d/18pm_camera/work/18pro-to-17pro-ksu')
OUT=TASK/'evidence/leica-moment-nezha28/resume-20261008/lsposed'
OUT.mkdir(exist_ok=True)
local_only_value=os.environ.get('LEICA_LOCAL_ONLY','0')
assert local_only_value in ('0','1'),'LEICA_LOCAL_ONLY must be 0 or 1'
LOCAL_ONLY=local_only_value=='1'
local_only_base_value=os.environ.get('LEICA_LOCAL_ONLY_BASE_VERSION')
assert local_only_base_value is None or LOCAL_ONLY,'LEICA_LOCAL_ONLY_BASE_VERSION requires LEICA_LOCAL_ONLY=1'
JDK=Path('/Users/kobbin/.local/jdk/jdk-17.0.2.jdk/Contents/Home')
SDK=Path('/Users/kobbin/.local/android-sdk')
BT=SDK/'build-tools/34.0.0'
ANDROID=SDK/'platforms/android-34/android.jar'
API=TASK/'runtime/lsposed/xposed-api-82.jar'
API.parent.mkdir(exist_ok=True)
if not API.exists(): shutil.copyfile('/private/tmp/xposed-api-82.jar',API)
API_SHA=hashlib.sha256(API.read_bytes()).hexdigest()
MODERN_API=TASK.parents[1]/'work/release231-20261018/api102/api-102.0.0-classes.jar'
MODERN_API_SHA='a515dd7a53cd7a47c05e101dff77d61acb3091a97b20a885b9ea3494412db985'
assert hashlib.sha256(MODERN_API.read_bytes()).hexdigest()==MODERN_API_SHA,'API102 dependency changed'
API_CLASSPATH=f'{ANDROID}:{API}:{MODERN_API}'
ENV=dict(os.environ,JAVA_HOME=str(JDK),PATH=str(JDK/'bin')+os.pathsep+os.environ['PATH'])
def run(*cmd):
    r=subprocess.run([str(x) for x in cmd],env=ENV,capture_output=True,text=True)
    assert r.returncode==0,r.stdout+r.stderr
    return r.stdout
state=OUT/'build-state.json'
paired_full_hashes={}
if local_only_base_value is not None:
    assert local_only_base_value.isdecimal(),'LEICA_LOCAL_ONLY_BASE_VERSION must be numeric'
    version=int(local_only_base_value)
    full_report_path=OUT/str(version)/'report.json'
    assert state.is_file() and full_report_path.is_file(),'paired full build state/report missing'
    full_state=json.loads(state.read_text())
    full_report=json.loads(full_report_path.read_text())
    expected_apk=OUT/str(version)/f'leica-camera-0.{version}-build{version}.apk'
    assert full_state['versionCode']==full_report['versionCode']==version,'paired full versionCode mismatch'
    assert full_state['versionName']==full_report['versionName']==f'0.{version}','paired full versionName mismatch'
    assert full_state['apk']==full_report['apk']==str(expected_apk),'paired full APK path mismatch'
    assert expected_apk.is_file(),'paired full APK missing'
    full_apk=Path(full_report['apk'])
    full_apk_sha=hashlib.sha256(full_apk.read_bytes()).hexdigest()
    assert full_state['sha256']==full_report['sha256']==full_apk_sha,'paired full APK SHA mismatch'
    paired_full_hashes={p:hashlib.sha256(p.read_bytes()).hexdigest() for p in (state,full_report_path,full_apk)}
    build=OUT/'local-only'/str(version)
    assert not build.exists(),f'paired local-only output already exists: {build}'
    output_state=build/'build-state.json'
else:
    independent=TASK/'evidence/leica-moment-nezha28/resume-20261009/independent-app'
    version=max([86]+[int(p.name) for p in independent.iterdir() if p.is_dir() and p.name.isdigit()]+[json.loads(state.read_text())['versionCode'] if state.exists() else 86]+[int(p.name) for p in OUT.iterdir() if p.is_dir() and p.name.isdigit()])+1
    issuer_state=TASK/"evidence/activation-issuer/build-state.json"
    if issuer_state.exists(): version=max(version,json.loads(issuer_state.read_text())["versionCode"]+1)
    build=OUT/str(version)
    output_state=state
build.mkdir(parents=local_only_base_value is not None)
classes=build/'classes';classes.mkdir()
dex=build/'dex';dex.mkdir()
source=build/'LeicaFlavor.java'
flavor_source=(SRC/'LeicaFlavor.java').read_text().replace('build=87;',f'build={version};')
program_source=(SRC/'P.java').read_text()
if LOCAL_ONLY:
    flavor_source,program_source=apply_local_only_variant(flavor_source,program_source)
    shutil.copyfile(SRC/'local_only_variant.py',build/'local_only_variant.py')
source.write_text(flavor_source.replace('de.robv.android.xposed','com.kobbin.leicaflavor.compat'))
sources=[source]
source_names=('MomentLicense.java','MomentActivation.java','MomentTrial.java','P.java','CameraStartup.java','RearMenu.java','GalleryMomentEntry.java','GalleryDiagnostics.java')
if LOCAL_ONLY:
    source_names=('MomentLicense.java','MomentTrial.java','P.java','CameraStartup.java','RearMenu.java')
for name in source_names:
    dest=build/name
    if LOCAL_ONLY and name=='P.java': dest.write_text(program_source)
    else: dest.write_text((SRC/name).read_text().replace('de.robv.android.xposed','com.kobbin.leicaflavor.compat'))
    sources.append(dest)
for original in [SRC/'LegacyEntry.java',SRC/'ModernEntry.java',*sorted((SRC/'compat').rglob('*.java'))]:
    assert original.is_file(),original
    dest=build/original.relative_to(SRC)
    dest.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(original,dest)
    sources.append(dest)
signing=TASK.parents[1]/'sh/.leica-signing'
public=base64.b64encode((signing/'public.der').read_bytes()).decode()
key_source=build/'MomentLicenseKey.java'
key_source.write_text('package com.kobbin.leicaflavor; final class MomentLicenseKey { static final String VALUE="'+public+'"; }')
sources.append(key_source)
run(JDK/'bin/javac','--release','8','-proc:none','-encoding','UTF-8','-cp',API_CLASSPATH,'-d',classes,*sources)
check=run(JDK/'bin/java','-cp',f'{classes}:{API_CLASSPATH}','com.kobbin.leicaflavor.LeicaFlavor')
print(check.strip(),flush=True)
if LOCAL_ONLY:
    for option in ('--editor','--restore-editor-scope','--gallery','--hold-editor-provider','--unknown'):
        rejected=subprocess.run([str(JDK/'bin/java'),'-cp',str(classes),'com.kobbin.leicaflavor.P',option,str(build)],
                                env=ENV,capture_output=True,text=True)
        assert rejected.returncode!=0 and 'IllegalArgumentException' in rejected.stderr,option
    print('PASS: local-only P rejects removed editor/Gallery/provider options and unknown flags',flush=True)
else:
    print(run(JDK/'bin/java','-cp',f'{classes}:{ANDROID}:{API}','com.kobbin.leicaflavor.GalleryMomentEntry').strip(),flush=True)
    print(run(JDK/'bin/java','-cp',f'{classes}:{ANDROID}:{API}','com.kobbin.leicaflavor.GalleryDiagnostics').strip(),flush=True)
print(run(JDK/'bin/java','-cp',classes,'com.kobbin.leicaflavor.MomentTrial').strip(),flush=True)
code=run(TASK.parents[1]/'sh/generate_activation_key.sh').strip()
print(run(JDK/'bin/java','-cp',classes,'com.kobbin.leicaflavor.MomentLicense',code,public).strip(),flush=True)
rules=build/'r8.pro'
rules.write_text('''-keep class com.kobbin.leicaflavor.LegacyEntry { *; }
-keep class com.kobbin.leicaflavor.ModernEntry { *; }
-keep class com.kobbin.leicaflavor.compat.** { *; }
-keep class com.kobbin.leicaflavor.LeicaFlavor { public <init>(); public void handleLoadPackage(...); }
-keep class com.kobbin.leicaflavor.LeicaFlavor$Launch { *; }
-keep class com.kobbin.leicaflavor.P { public static void main(java.lang.String[]); }
-keepattributes InnerClasses,EnclosingMethod
-printmapping mapping.txt
''')
run(JDK/'bin/java','-cp',BT/'lib/d8.jar','com.android.tools.r8.R8','--release','--lib',ANDROID,'--lib',API,'--lib',MODERN_API,
    '--pg-conf',rules,'--min-api','29','--output',dex,*sorted(classes.rglob('*.class')))
if LOCAL_ONLY:
    dex_bytes=(dex/'classes.dex').read_bytes()
    for forbidden in ('com.miui.mediaeditor','com.miui.mediaeditor.api','GalleryMomentEntry','GalleryDiagnostics',
                      'MomentActivation','EditorSnapshot','original-editor.apk','--gallery','--restore-editor-scope',
                      '--hold-editor-provider'):
        assert forbidden.encode() not in dex_bytes,'local-only DEX contains '+forbidden
    print('PASS: local-only DEX excludes editor, Gallery, provider and activation symbols',flush=True)
manifest=build/'AndroidManifest.xml'
manifest.write_text(f'''<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="com.kobbin.leicaflavor" android:versionCode="{version}" android:versionName="0.{version}"><uses-sdk android:minSdkVersion="29" android:targetSdkVersion="34"/><application android:icon="@mipmap/ic_launcher" android:roundIcon="@mipmap/ic_launcher" android:label="Leica camera" android:description="@string/module_description" android:allowBackup="false"><meta-data android:name="miui.rear.policy" android:value="1"/><meta-data android:name="xposedmodule" android:value="true"/><meta-data android:name="xposeddescription" android:value="原签名系统相机：徕卡一瞬兼容适配"/><meta-data android:name="xposedminversion" android:value="82"/><meta-data android:name="xposedscope" android:resource="@array/xposed_scope"/><activity android:icon="@mipmap/ic_launcher" android:name="com.kobbin.leicaflavor.LeicaFlavor$Launch" android:label="Leica camera" android:exported="true" android:theme="@android:style/Theme.Material.NoActionBar"><intent-filter><action android:name="android.intent.action.MAIN"/><category android:name="android.intent.category.LAUNCHER"/></intent-filter></activity></application></manifest>''')
shutil.copytree(SRC/'branding/res',build/'res')
res=build/'res/values';res.mkdir(parents=True,exist_ok=True)
scope_packages=['com.android.camera'] if LOCAL_ONLY else ['com.android.camera','com.miui.mediaeditor']
scope_xml='<resources><string-array name="xposed_scope">'+''.join(f'<item>{package}</item>' for package in scope_packages)+'</string-array></resources>'
(res/'scope.xml').write_text(scope_xml)
(res/'strings.xml').write_text('<resources><string name="module_description">原签名系统相机：徕卡一瞬兼容适配</string></resources>')
if LOCAL_ONLY: assert 'com.miui.mediaeditor' not in (res/'scope.xml').read_text()
compiled=build/'res.zip'
run(BT/'aapt2','compile','--dir',build/'res','-o',compiled)
unsigned=build/'unsigned.apk'
run(BT/'aapt2','link','-I',ANDROID,'--manifest',manifest,'-o',unsigned,compiled)
with zipfile.ZipFile(unsigned,'a') as z:
    z.write(dex/'classes.dex','classes.dex')
    z.writestr('assets/xposed_init','com.kobbin.leicaflavor.LegacyEntry\n')
    z.writestr('META-INF/xposed/java_init.list','com.kobbin.leicaflavor.ModernEntry\n')
    z.writestr('META-INF/xposed/module.prop','minApiVersion=102\ntargetApiVersion=102\nstaticScope=true\nautoHotReload=false\nexceptionMode=passthrough\n')
    z.writestr('META-INF/xposed/scope.list','\n'.join(scope_packages)+'\n')
run(BT/'zipalign','-f','4',unsigned,build/'aligned.apk')
apk=build/f'leica-camera-0.{version}-build{version}.apk'
run(BT/'apksigner','sign','--ks','/Users/kobbin/.android/debug.keystore','--ks-key-alias','androiddebugkey','--ks-pass','pass:android','--out',apk,build/'aligned.apk')
run(BT/'apksigner','verify',apk)
badging=run(BT/'aapt','dump','badging',apk)
assert f"versionCode='{version}' versionName='0.{version}'" in badging
assert "application-label:'Leica camera'" in badging
assert re.search(r"application:.*icon='[^']+'",badging)
assert re.search(r"launchable-activity:.*icon='[^']+'",badging)
assert re.search(r"launchable-activity:.*label='Leica camera'",badging)
if LOCAL_ONLY:
    resource_dump=run(BT/'aapt','dump','--values','resources',apk)
    assert 'com.android.camera' in resource_dump and 'com.miui.mediaeditor' not in resource_dump
with zipfile.ZipFile(apk) as z:
    assert z.read('assets/xposed_init')==b'com.kobbin.leicaflavor.LegacyEntry\n'
    assert z.read('META-INF/xposed/java_init.list')==b'com.kobbin.leicaflavor.ModernEntry\n'
    assert z.read('META-INF/xposed/scope.list')==('\n'.join(scope_packages)+'\n').encode()
    assert all(not n.startswith('de/robv/') for n in z.namelist())
    names=run(BT/'dexdump',dex/'classes.dex')
    descriptors=re.findall(r"Class descriptor\s*:\s*'([^']+)'",names)
    assert not any(n.startswith(('Lde/robv/android/xposed/','Lio/github/libxposed/api/')) for n in descriptors)
row=dict(versionCode=version,versionName=f'0.{version}',apk=str(apk),sha256=hashlib.sha256(apk.read_bytes()).hexdigest(),apiCompileOnlySha256=API_SHA,label='Leica camera',launcherLabel='Leica camera',scope=scope_packages,originalCameraApkModified=False,hostCheck=check.strip(),phoneVerified=False,trialFreeUses=3,trialModes=['M3','M9'],trialCharge='official-processing-complete; shared; persistent task IDs',activationSeconds=600,activationUse='first-redemption; permanent local grant',obfuscated=True,signingPublicKeySha256=hashlib.sha256((signing/'public.der').read_bytes()).hexdigest())
if LOCAL_ONLY: row['variant']='local-only'
row.update(modernApiCompileOnlySha256=MODERN_API_SHA,legacyApi=82,modernMinApi=102,modernTargetApi=102,frameworkRuntimeVerified=False)
output_state.write_text(json.dumps(row,indent=2,ensure_ascii=False)+'\n')
(build/'report.json').write_text(output_state.read_text())
for path,digest in paired_full_hashes.items(): assert hashlib.sha256(path.read_bytes()).hexdigest()==digest,'paired full artifact changed during LocalOnly build'
(build/'badging.txt').write_text(badging)
print(json.dumps(row,ensure_ascii=False),flush=True)
