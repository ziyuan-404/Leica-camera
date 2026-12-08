"""Keep original AWB calls intact; expose progress around native installation."""

def prepare(text):
    def before(marker, stage):
        nonlocal text
        assert text.count(marker) == 1, (stage, text.count(marker))
        text = text.replace(marker, " send({event:'native-awb-stage',stage:'" + stage + "'});\n" + marker, 1)

    before(' if(awbWrapperStopped||awbWrapperHooks.length||awbWrapperInstances().length)', 'fresh-check')
    before(' awbWrapperNative(awbWrapperCore,0x1eee1c,', 'core-entry')
    before(' for(const row of awbLoadSpec.slots)', 'core-table-check')
    before(' awbWrapperNative(awbWrapperSource,0xacd0,', 'set-interface')
    before(' const cacheRoot=awbWrapperCore.base.add(0x36a306);', 'cache-root')
    before(" const power=privateFactoryModule('/vendor/lib64/libcameraopt.so'", 'pool-resolution')
    before(' liveCodeModule=new CModule(liveCode,', 'callback-compile')
    before(' if(new NativeFunction(liveCodeModule.state_size,', 'callback-init')
    before(" const qcom=privateFactoryModule('/odm/lib64/hw/camera.qcom.core.so'", 'hook-install')
    before(' Interceptor.flush();liveTimer=', 'hook-flush')
    before(" send({event:'native-awb-ready',routing:false});", 'callbacks-ready')
    marker = '\n(async()=>{try{'
    position = text.rindex(marker)
    driver = text[position:]
    assert driver.endswith('}})();\n')
    # Leave message dispatch before invoking any original CHI function.
    driver = driver.replace(marker, "\nrecv('leica-start',()=>{setImmediate(async()=>{try{", 1)
    driver = driver[:-len('}})();\n')] + '}});});\n'
    call = '  const result=await rpc.exports.load();'
    assert driver.count(call) == 1
    driver = driver.replace(call, "  send({event:'native-awb-stage',stage:'native-load'});\n" + call + "\n  send({event:'native-awb-stage',stage:'native-loaded'});", 1)
    return text[:position] + driver
