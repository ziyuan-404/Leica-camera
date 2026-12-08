try {
const fd=AGENT_FD;
const open=new SystemFunction(Module.getGlobalExportByName('open'),'int',['pointer','int']);
const dup3=new SystemFunction(Module.getGlobalExportByName('dup3'),'int',['int','int','int']);
const close=new NativeFunction(Module.getGlobalExportByName('close'),'int',['int']);
const copy=open(Memory.allocUtf8String('/proc/self/fd/'+fd),0x80000);
if(copy.value<0)throw Error('open '+copy.errno);
const result=dup3(copy.value,fd,0x80000);close(copy.value);
if(result.value!==fd)throw Error('dup3 '+result.errno);
send({event:'__leica_ready__',fd});
}catch(e){send({event:'__leica_failed__',error:String(e)});}
