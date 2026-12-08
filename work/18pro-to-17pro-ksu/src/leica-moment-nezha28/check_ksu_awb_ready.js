// Execute the actual delivery driver: no native load before host startup signal.
const fs = require('fs'), vm = require('vm'), assert = require('assert');
const data = fs.readFileSync(process.argv[2], 'utf8');
const suffix = data.slice(data.lastIndexOf("\nrecv('leica-start'"));
async function check(readyAfter, expected) {
  let attempts = 0, loads = 0, modes = [], messages = [], start, deferred;
  const context = {
    recv: (name, callback) => {assert.strictEqual(name,'leica-start');start=callback;},
    Process: {
      enumerateModules: () => [{path:'/odm/lib64/camera/components/com.xiaomi.stats.awb.so',
        base:{add:()=>({readPointer:()=>({isNull:()=>++attempts<readyAfter})})}}],
      findModuleByAddress: () => ({path:'/odm/lib64/hw/camera.qcom.core.so'})
    },
    setTimeout: fn => fn(),
    setImmediate: fn => {assert.strictEqual(deferred,undefined);deferred=fn;},
    rpc: {exports: {load: ()=>{loads++;return true;}, selectmode: n=>modes.push(n)}},
    send: message => messages.push(message)
  };
  vm.runInNewContext(suffix, context);
  assert.strictEqual(loads,0);assert.strictEqual(attempts,0);assert.strictEqual(messages.length,0);
  assert.strictEqual(typeof start,'function');
  await start({type:'leica-start'});
  assert.strictEqual(loads,0);assert.strictEqual(attempts,0);
  assert.strictEqual(typeof deferred,'function');
  await deferred();
  const final=messages.filter(x=>x.event==='__leica_ready__'||x.event==='__leica_failed__');
  assert.strictEqual(final.length, 1);
  assert.strictEqual(final[0].event, expected ? '__leica_ready__' : '__leica_failed__');
  assert.strictEqual(loads, expected ? 1 : 0);
  assert.deepStrictEqual(modes, expected ? [1] : []);
  assert.strictEqual(attempts, expected ? readyAfter : 1200);
  assert.strictEqual(messages.filter(x=>x.event==='native-awb-stage').length,expected?2:0);
}
(async()=>{for(const n of [1,3,100,1200])await check(n,true);await check(1201,false);console.log('PASS: native initialization only after host signal; CHI readiness and bounded timeout preserve routing');})().catch(e=>{console.error(e);process.exit(1);});
