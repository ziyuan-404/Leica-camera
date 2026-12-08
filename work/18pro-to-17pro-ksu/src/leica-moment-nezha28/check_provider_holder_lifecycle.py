"""Guard the boot-owned editor provider holder and all readiness writers."""
from pathlib import Path
import subprocess

here = Path(__file__).resolve().parent
source = here.parent / 'system-app-integration' / 'lsposed' / 'P.java'
p = source.read_text()
service = (here / 'ksu_service.sh').read_text()
editor = (here / 'ksu_editor_install.sh').read_text()
action = (here / 'ksu_action.sh').read_text()
customize = (here / 'ksu_customize.sh').read_text()

# The normal hold path must return before the old adapter-installed branch.
main = p[p.index('public static void main('):]
hold_branch = main[main.index('if(hold){'):main.index('String expected=null;')]
assert 'holdEditorProvider(root,ownerPid,ownerTicks,ownerBoot);' in hold_branch
assert 'return;' in hold_branch
assert 'currentUid()!=0' in p
assert 'getContentProviderExternal",String.class,int.class,ib,String.class' in p
assert 'removeContentProviderExternalAsUser",String.class,ib,int.class' in p
assert 'verifyEditorReady(root)' in p and 'resolvedProvider(EDITOR_AUTHORITY)' in p
assert 'indexedDigest(root,"original-editor.apk")' in p
assert 'EDITOR_SIGNER_SHA256' in p and 'state.editorScope' in p
assert 'content call' not in p and 'startActivity' not in p
alive = p[p.index('private static boolean binderAlive'):p.index('private static void holdEditorProvider')]
assert 'getMethod("isBinderAlive")' in alive and 'getMethod("pingBinder")' in alive

# Boot is the sole holder owner; readiness follows a bounded, identity-checked handshake.
assert service.index('trap controller_exit EXIT') < service.index('if editor_prepare; then')
assert service.index('trap controller_exit EXIT') < service.index('if gallery_holder_start; then')
assert '--hold-editor-provider "$holder_moddir" "$holder_owner_pid" "$holder_owner_ticks" "$holder_owner_boot"' in service
assert '>> "$holder_log" 2>&1 </dev/null 9>&- &' in service
assert 'holder_expected_ready=' in service and 'holder_process_matches "$holder_pid"' in service
assert 'holder_owner_start_ticks "$holder_pid"' in service
assert 'holder_child_alive' in service and 'kill -KILL "$holder_pid"' in service
assert '[ "$holder_wait" -lt 20 ]' in service and '[ "$holder_wait" -lt 10 ]' in service
assert '[ "$holder_wait" -lt 5 ]' in service and 'no automatic restart' in service
assert 'cmd package unstop' not in service and 'content call' not in service
assert 'am force-stop --user 0 com.miui.mediaeditor' not in service
exit_handler = service[service.index('controller_exit() {'):service.index('\ntrap controller_exit EXIT')]
assert 'holder_stop_owned' in exit_handler
assert "pending:provider-owner-stopped' > \"$RUNDIR/gallery-status\"" in exit_handler

# Installer/action validate package and scope but never declare Gallery ready or own a holder.
assert 'editor_provider_prewarm' not in editor
assert 'cmd package unstop' not in editor and '/system/bin/content call' not in editor
cache = editor[editor.index('gallery_cache='):editor.index("echo 'GALLERY_EDITOR_APK_READY")]
assert 'am force-stop --user 0 com.miui.gallery' in cache
assert 'com.miui.mediaeditor' not in cache
assert 'GALLERY_EDITOR_PACKAGE_READY' in editor and 'GALLERY_EDITOR_READY' not in editor
success = action[action.index('if editor_prepare; then'):action.index('\nif [ "$(getprop')]
success_body = success.split('else', 1)[0]
assert 'gallery-status' not in success_body and 'ready' not in success_body.lower()
assert 'pending:action-editor-check' in action
assert '开机服务持有 provider 后确认' in customize

for script in ('ksu_service.sh', 'ksu_editor_install.sh', 'ksu_action.sh', 'ksu_customize.sh'):
    subprocess.run(['/bin/sh', '-n', str(here / script)], check=True)

print('PASS: root-only signed holder, exact owner cleanup, boot-only Gallery readiness, and shell syntax')
