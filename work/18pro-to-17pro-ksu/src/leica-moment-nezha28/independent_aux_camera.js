// Package compatibility applies only to this independent process's framework check.
const ownPackage = 'com.kobbin.leicacamera';
function auxIdentity(packageName) {
  return String(packageName) === ownPackage ? 'com.android.camera' : packageName;
}
if (typeof Java === 'undefined') {
  if (auxIdentity(ownPackage) !== 'com.android.camera' || auxIdentity('other.app') !== 'other.app') throw new Error('Aux identity scope');
} else {
  Java.performNow(() => {
    const runtime = Java.use('dalvik.system.VMRuntime');
    runtime.getRuntime().setHiddenApiExemptions(Java.array('java.lang.String', ['L']));
    const stub = Java.use('android.hardware.camera2.impl.CameraExtStub');
    const method = stub.isAuxCameraClient.overload('java.lang.String');
    method.implementation = function (packageName) {
      return method.call(this, auxIdentity(packageName));
    };
    send({event:'independent-aux-identity-installed', pid:Process.id});
  });
  Java.perform(() => {
    // Disable optional geotag prompts for the two local still-photo modes.
    const data = Java.use('com.android.camera.data.data.v');
    data.q0.overload('boolean').implementation = () => false;
    data.l0.overload().implementation = () => false;
    send({event:'independent-geotag-disabled', pid:Process.id});
  });
  rpc.exports = {stop() {return {processLocal:true, clearedOnProcessExit:true};}};
}
