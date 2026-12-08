"""Apply the explicit local-only source variant to isolated APK build inputs."""


def apply_local_only_variant(flavor, program):
    gallery_start = "    static void installGalleryMomentEntry(XC_LoadPackage.LoadPackageParam lp) throws Throwable {\n"
    gallery_end = "    @Override public void handleLoadPackage(XC_LoadPackage.LoadPackageParam lp) throws Throwable {\n"
    assert flavor.count(gallery_start) == 1 and flavor.count(gallery_end) == 1, "LeicaFlavor entry anchors changed"
    start, end = flavor.index(gallery_start), flavor.index(gallery_end)
    entry = flavor[start:end]
    assert all(token in entry for token in ("MomentActivation.install", "GalleryMomentEntry.install", "LeicaGalleryEntry"))
    flavor = flavor[:start] + flavor[end:]

    dispatch = '        if ("com.miui.mediaeditor".equals(lp.packageName)) {\n            installGalleryMomentEntry(lp); return;\n        }\n'
    assert flavor.count(dispatch) == 1, "LeicaFlavor editor dispatch anchor changed"
    flavor = flavor.replace(dispatch, "", 1)
    assert not any(token in flavor for token in (
        "com.miui.mediaeditor", "GalleryMomentEntry", "GalleryDiagnostics", "MomentActivation",
        "installGalleryMomentEntry", "LeicaGalleryEntry",
    )), "editor entry leaked into local-only LeicaFlavor"

    for constant in (
        '    private static final String EDITOR_PACKAGE="com.miui.mediaeditor";\n',
        '    private static final String EDITOR_AUTHORITY="com.miui.mediaeditor.api";\n',
        '    private static final String EDITOR_SIGNER_SHA256="c9009d01ebf9f5d0302bc71b2fe9aa9a47a432bba17308a3111b75d7b2149025";\n',
        '    private static final String RUNDIR="/data/adb/leica-camera-runtime";\n',
        '    private static final String MODULEDIR="/data/adb/modules/leica_camera_nezha28";\n',
    ):
        assert program.count(constant) == 1, "P.java constant anchor changed: " + constant.strip()
        program = program.replace(constant, "", 1)

    editor_start = "    private static final class EditorSnapshot{\n"
    main_start = "    public static void main(String[] args)throws Exception{\n"
    assert program.count(editor_start) == 1 and program.count(main_start) == 1, "P.java editor block anchors changed"
    start, end = program.index(editor_start), program.index(main_start)
    editor_block = program[start:end]
    assert all(token in editor_block for token in (
        "editorSnapshot()", "verifyEditorReady", "holdEditorProvider", "restoreEditorScope",
    )), "P.java editor/provider block changed"
    program = program[:start] + program[end:]

    program = remove_original_editor_verification(program)

    class_end = program.rfind("\n}")
    assert class_end > program.index(main_start), "P.java main/class boundary changed"
    old_main = program[program.index(main_start):class_end]
    assert all(token in old_main for token in (
        "--check", "--repair", "--repair-files", "--uninstall", "--editor",
        "--restore-editor-scope", "--gallery", "--hold-editor-provider", "LC_CAMERA_UPDATE", "LC_ADAPTER",
    )), "P.java main operation anchors changed"
    local_main = '''    public static void main(String[] args)throws Exception{
        boolean check=args.length==2&&args[0].equals("--check");
        boolean repair=args.length==2&&args[0].equals("--repair");
        boolean files=args.length==2&&args[0].equals("--repair-files");
        boolean uninstall=args.length==2&&args[0].equals("--uninstall");
        boolean single=args.length==1&&!args[0].startsWith("--");
        if(!single&&!check&&!repair&&!files&&!uninstall)throw new IllegalArgumentException("unsupported operation");
        File root=new File(single?args[0]:args[1]).getCanonicalFile();
        try{
            if(repair||files||uninstall)repairControls(root);
            String expected=verify(root);
            if(uninstall){
                if(owned("com.android.camera","a53caba631d2e76510546e351f2cd24c5259c08383a9825d59a19e845fb3e7b0",true))System.out.println("LC_CAMERA_UPDATE");
                if(owned("com.kobbin.leicaflavor",expected,false))System.out.println("LC_ADAPTER");
            }else if(!check&&!files)installed(expected);
        }catch(Exception e){
            if(!check&&root.getPath().equals("/data/adb/modules/leica_camera_nezha28")){
                new FileOutputStream(new File(root,"disable")).close();
                new ProcessBuilder("/system/bin/setprop","sys.leica_camera.guard","blocked").start().waitFor();
            }
            Throwable reason=e instanceof java.lang.reflect.InvocationTargetException?((java.lang.reflect.InvocationTargetException)e).getCause():e;
            System.err.println("Leica camera: 状态校验失败，请重新安装正式包并重启。 code="+reason.getClass().getSimpleName()+":"+reason.getMessage());
            System.exit(1);
        }
    }
'''
    program = program[:program.index(main_start)] + local_main + program[class_end:]
    assert "Signature.getInstance(\"SHA256withECDSA\")" in program
    assert all(token not in program for token in (
        "EDITOR_", "RUNDIR", "MODULEDIR", "EditorSnapshot", "editorSnapshot", "Gallery",
        "ProviderInfo", "Provider", "com.miui.mediaeditor", "original-editor.apk", "--editor",
        "--restore-editor-scope", "--gallery", "--hold-editor-provider",
    )), "editor/provider code leaked into local-only P.java"
    assert all(token in program for token in (
        "repairControls(root)", "String expected=verify(root)", "installed(expected)",
        "LC_CAMERA_UPDATE", "LC_ADAPTER", "SHA256withECDSA", "sys.leica_camera.guard",
    )), "local-only P.java lost a signed-state or rollback invariant"
    return flavor, program


def remove_original_editor_verification(program):
    verify_225 = 'if(ownApk||path.equals("original-editor.apk")||path.endsWith(".sh")||path.endsWith(".js")||path.startsWith("bin/"))'
    verify_229 = 'if(ownApk||path.equals("original-editor.apk")||path.equals("stock-editor.sha256")||path.endsWith(".sh")||path.endsWith(".js")||path.startsWith("bin/"))'
    anchors = (verify_225, verify_229)
    assert sum(program.count(anchor) for anchor in anchors) == 1, "P.java editor APK verification anchor changed or duplicated"
    anchor = next(anchor for anchor in anchors if anchor in program)
    return program.replace(anchor, anchor.replace('||path.equals("original-editor.apk")', ''), 1)
