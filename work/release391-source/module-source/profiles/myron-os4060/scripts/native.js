'use strict';

const m10rBokehPolicy = (() => {
  const enabled = true;
  const providers = Object.freeze({
    'com.xiaomi.plugin.jpegrAggr': 'com.xiaomi.plugin.jpegrAggr.nezha28',
    'com.xiaomi.plugin.mialgoallinone': 'com.xiaomi.plugin.mialgoallinone.nezha28',
    'com.xiaomi.plugin.mileicafilter': 'com.xiaomi.plugin.mileicafilter.nezha28',
    'com.xiaomi.plugin.filmnoise': 'com.xiaomi.plugin.filmnoise.nezha28',
    'com.xiaomi.plugin.legendST': 'com.xiaomi.plugin.legendST.nezha28',
    'com.xiaomi.plugin.offcammfnr': 'com.xiaomi.plugin.offcammfnr.nezha28',
    'com.xiaomi.plugin.offcamformatconvertor': 'com.xiaomi.plugin.offcamformatconvertor.nezha28',
    'com.xiaomi.plugin.offcamjpeg': 'com.xiaomi.plugin.offcamjpeg.nezha28'
  });

  function nativeLegend(value) {
    return enabled && value === 3 ? 1 : value;
  }

  function isBokehProvider(name) {
    return Object.prototype.hasOwnProperty.call(providers, name);
  }

  function factoryChoice(scope, name) {
    if (!scope || ![0, 1].includes(scope.type)) return null;
    const legend = nativeLegend(scope.legend);
    if ((scope.type === 0 || scope.type === 1 && name === 'com.xiaomi.plugin.mileicafilter') &&
        scope.module === 256 && scope.operation === 0x8002 && [1, 2].includes(legend) && isBokehProvider(name)) {
      return providers[name];
    }
    if (scope.type === 1 && scope.module === 256 && [0x8001, 0x9002, 0x8002].includes(scope.operation) &&
        name === 'com.xiaomi.plugin.asd') return name + '.nezha28';
    if (scope.module === 256 && [0x8001, 0x9002].includes(scope.operation) && [1, 2].includes(legend) &&
        isBokehProvider(name)) return providers[name];
    return null;
  }

  function metadataScopeAllowed(type, operation) {
    return [0, 1].includes(type) && [0x8001, 0x9002, 0x8002].includes(operation);
  }

  function metadataNameAllowed(type, operation, name) {
    if (operation !== 0x8002) return true;
    return type === 0 && isBokehProvider(name) ||
      type === 1 && (name === 'com.xiaomi.plugin.asd' || name === 'com.xiaomi.plugin.mileicafilter');
  }

  function signature(value, legend) {
    legend = nativeLegend(legend);
    if (typeof value !== 'string' || value.length === 0 || value.length > 768 || ![1, 2].includes(legend)) return null;
    return value.replace(/_LEGEND(?:MONOPAN)?$/, '') + (legend === 2 ? '_LEGENDMONOPAN' : '_LEGEND');
  }

  function graph(type, operation, flag68, moduleId, rawLegend) {
    const legend = nativeLegend(rawLegend);
    if (type !== 0 || flag68 === 1 || moduleId !== 256 || ![1, 2].includes(legend)) return null;
    if (operation === 0x8002) {
      return '/data/vendor/camera/leica-moment-nezha28/config-delta/xiaomi/' +
        (legend === 2 ? 'monopanbokeh353.json' : 'legendbokeh353.json');
    }
    if (operation === 0x8001 || operation === 0x9002) {
      return '/odm/etc/camera/xiaomi/' + (legend === 2 ? 'legendmonopansnapshot.json' : 'legendsnapshot.json');
    }
    return null;
  }

  function captureBytes(before, rawLegend, raw, component) {
    const legend = nativeLegend(rawLegend);
    const out = before.slice();
    out[0] = 0xf4;
    out[2] = legend === 2 ? 8 : 7;
    if (legend === 1 && !raw) {
      if (component.includes('FormatConvertorInstancePreRawEmbeder')) out[4] = 0xbc;
      if (component.includes('FormatConvertorInstance')) out[3] = 0x24;
    }
    return out;
  }

  function ruleCheck() {
    const ordinary = [[0x8001, 1, '/odm/etc/camera/xiaomi/legendsnapshot.json'],
      [0x9002, 2, '/odm/etc/camera/xiaomi/legendmonopansnapshot.json']];
    for (const [op, legend, expected] of ordinary) {
      if (graph(0, op, 0, 256, legend) !== expected) throw Error('existing session graph changed');
    }
    if (graph(0, 0x8002, 0, 256, 3) !== '/data/vendor/camera/leica-moment-nezha28/config-delta/xiaomi/legendbokeh353.json') throw Error('M10R graph scope');
    if (graph(0, 0x8002, 0, 256, 2) !== '/data/vendor/camera/leica-moment-nezha28/config-delta/xiaomi/monopanbokeh353.json') throw Error('Monopan graph scope');
    for (const args of [[1,0x8002,0,256,3],[0,0x8002,1,256,3],[0,0x8002,0,163,3],[0,0x8000,0,256,3],[0,0x9003,0,256,3]]) {
      if (graph(...args) !== null) throw Error('graph scope widened');
    }
    if (factoryChoice({type:0,module:256,operation:0x8002,legend:3},'com.xiaomi.plugin.mialgoallinone') !== 'com.xiaomi.plugin.mialgoallinone.nezha28') throw Error('factory M10R route');
    if (factoryChoice({type:0,module:256,operation:0x8002,legend:3},'com.xiaomi.plugin.offcamjpeg') !== 'com.xiaomi.plugin.offcamjpeg.nezha28') throw Error('factory M10R providers');
    if (factoryChoice({type:1,module:256,operation:0x8002,legend:3},'com.xiaomi.plugin.mialgoallinone') !== null) throw Error('factory type-1 route widened');
    if (factoryChoice({type:1,module:256,operation:0x8002,legend:3},'com.xiaomi.plugin.mileicafilter') !== 'com.xiaomi.plugin.mileicafilter.nezha28') throw Error('factory type-1 filter route');
    if (factoryChoice({type:0,module:256,operation:0x8001,legend:1},'com.xiaomi.plugin.mialgoallinone') !== 'com.xiaomi.plugin.mialgoallinone.nezha28') throw Error('M9/M3 route changed');
    if (factoryChoice({type:0,module:256,operation:0x8001,legend:1},'com.xiaomi.plugin.unknown') !== null) throw Error('unknown provider allowed');
    const sample = [0x78,1,0,3,4,5,6,7];
    const projected = captureBytes(sample,3,false,'FormatConvertorInstancePreRawEmbeder');
    if (projected[0] !== 0xf4 || projected[2] !== 7 || projected[3] !== 0x24 || projected[4] !== 0xbc || sample[0] !== 0x78) throw Error('capture style3 normalization');
    if (!metadataScopeAllowed(0,0x8002) || metadataScopeAllowed(2,0x8002) || metadataNameAllowed(1,0x8002,'com.xiaomi.plugin.mialgoallinone')) throw Error('metadata scope widened');
    return {passed:true, graphCases:9, factoryCases:7, captureStyle3:true};
  }

  return {enabled, providers, nativeLegend, isBokehProvider, factoryChoice, metadataScopeAllowed,
    metadataNameAllowed, signature, graph, captureBytes, ruleCheck};
})();

if (typeof module !== 'undefined' && module.exports) module.exports = m10rBokehPolicy;
const originalNativeApi=(()=>{
(()=>{
const isolatedFactorySpec={"groups":[{"name":"nezha28","directory":"/data/vendor/camera/leica-moment-nezha28/isolated-v84/nezha28","files":[{"buildId":"4b794e016e909081d93161413cabdf485587e7ba","sha256":"2007fbc50d3eef06eac929133a5506c5aa3540c3619968cdec61f5691c9a9269","file":"libMiPhotoFilter.so","source":"/Volumes/d/18pm_camera/work/18pro-to-17pro-ksu/src/nezha28-native/odm/lib64/libMiPhotoFilter.so","path":"/data/vendor/camera/leica-moment-nezha28/isolated-v84/nezha28/libMiPhotoFilter.so"},{"buildId":"b283b213ac04888ccb6a09f0b410647d5eff2b2c","sha256":"bc3fc1dc6797f1bef73fc4686ed11004f5a05d26dc04690b5c4fd91fcf38ce45","file":"libmialgo_monopan.so","source":"/Volumes/d/18pm_camera/work/18pro-to-17pro-ksu/src/nezha28-native/odm/lib64/libmialgo_monopan.so","path":"/data/vendor/camera/leica-moment-nezha28/isolated-v84/nezha28/libmialgo_monopan.so"},{"buildId":"5c5b9f75f7d8c7de4fc0b06100e36211","sha256":"7363b8f61dab02fc38b190dbc127e97565306a79a5b5ad2b0009e226de33cc6b","file":"com.xiaomi.plugin.filmnoise.so","source":"/Volumes/d/18pm_camera/work/18pro-to-17pro-ksu/src/nezha28-native/odm/lib64/camera/plugins/com.xiaomi.plugin.filmnoise.so","path":"/data/vendor/camera/leica-moment-nezha28/isolated-v84/nezha28/com.xiaomi.plugin.filmnoise.so","connect":16736,"connectHead":"3f2303d5fd7bbea9f30b00f9fd030091","vptr":51088,"canonical":"com.xiaomi.plugin.filmnoise","alias":"com.xiaomi.plugin.filmnoise.nezha28","creator":{"va":26740,"head":"3f2303d5ff4301d1fd7b02a9f65703a9"},"filterImports":[]},{"buildId":"60ccc9ca97a4613ab439501e5c67698f","sha256":"b98e4422ce7991d8ac55f2ec6eb88da0d08c1aad1752b90073819bb3ffe8c566","file":"com.xiaomi.plugin.mileicafilter.so","source":"/Volumes/d/18pm_camera/work/18pro-to-17pro-ksu/src/nezha28-native/odm/lib64/camera/plugins/com.xiaomi.plugin.mileicafilter.so","path":"/data/vendor/camera/leica-moment-nezha28/isolated-v84/nezha28/com.xiaomi.plugin.mileicafilter.so","connect":49800,"connectHead":"3f2303d5fd7bbea9f30b00f9fd030091","vptr":133488,"canonical":"com.xiaomi.plugin.mileicafilter","alias":"com.xiaomi.plugin.mileicafilter.nezha28","creator":{"va":73768,"head":"3f2303d5fd7bbea9f44f01a9fd030091"},"filterImports":[{"slot":134872,"symbol":"_ZN16ProcessorCreator12createFilterEN12videoprocess11VideoFormatEb"}]},{"buildId":"c2ad6a0b1e2026909ce3e89479173aec","sha256":"0769fbaec523b86ea2994fae4837ce495c9a5d3df18d82ef45aca0cd43b2576a","file":"com.xiaomi.plugin.offcammfnr.so","source":"/Volumes/d/18pm_camera/work/18pro-to-17pro-ksu/src/nezha28-native/odm/lib64/camera/preloadplugins/com.xiaomi.plugin.offcammfnr.so","path":"/data/vendor/camera/leica-moment-nezha28/isolated-v84/nezha28/com.xiaomi.plugin.offcammfnr.so","connect":134392,"connectHead":"3f2303d5fd7bbea9f30b00f9fd030091","vptr":411896,"canonical":"com.xiaomi.plugin.offcammfnr","alias":"com.xiaomi.plugin.offcammfnr.nezha28","creator":{"va":134752,"head":"3f2303d5fd7bbea9f44f01a9fd030091"},"filterImports":[]},{"buildId":"50a4ba45bedc612fcfe1596d99e2dedd","sha256":"4088aa45c7dc1577f906964077e8bb1b54a0b0c4511745b31fc600bbd53d9ae0","file":"com.xiaomi.plugin.offcamformatconvertor.so","source":"/Volumes/d/18pm_camera/work/18pro-to-17pro-ksu/src/nezha28-native/odm/lib64/camera/preloadplugins/com.xiaomi.plugin.offcamformatconvertor.so","path":"/data/vendor/camera/leica-moment-nezha28/isolated-v84/nezha28/com.xiaomi.plugin.offcamformatconvertor.so","connect":134392,"connectHead":"3f2303d5fd7bbea9f30b00f9fd030091","vptr":395512,"canonical":"com.xiaomi.plugin.offcamformatconvertor","alias":"com.xiaomi.plugin.offcamformatconvertor.nezha28","creator":{"va":134752,"head":"3f2303d5fd7bbea9f44f01a9fd030091"},"filterImports":[]},{"buildId":"1c206649e8724e9a99ab17e63ec59c4a","sha256":"470b1048aa51b6d75041f4c4b7dcd24c9f441dfed8e133112beebfff98f4eed2","file":"com.xiaomi.plugin.offcamjpeg.so","source":"/Volumes/d/18pm_camera/work/18pro-to-17pro-ksu/src/nezha28-native/odm/lib64/camera/preloadplugins/com.xiaomi.plugin.offcamjpeg.so","path":"/data/vendor/camera/leica-moment-nezha28/isolated-v84/nezha28/com.xiaomi.plugin.offcamjpeg.so","connect":118008,"connectHead":"3f2303d5fd7bbea9f30b00f9fd030091","vptr":362744,"canonical":"com.xiaomi.plugin.offcamjpeg","alias":"com.xiaomi.plugin.offcamjpeg.nezha28","creator":{"va":118368,"head":"3f2303d5fd7bbea9f44f01a9fd030091"},"filterImports":[]}]},{"name":"nezha28_asd","directory":"/data/vendor/camera/leica-moment-nezha28/official-asd/lib","files":[{"buildId":"e8503e76ded720095755e58f7c0e4b30cf32df8c","sha256":"dd7913dfd5ae2e7f5f86a3b866c83c7e04f3143130ce23c33cde9a213d6dc705","file":"libc++_shared.so","source":"/Volumes/d/18pm_camera/work/18pro-to-17pro-ksu/src/nezha28-native/odm/lib64/libc++_shared.so","path":"/data/vendor/camera/leica-moment-nezha28/official-asd/lib/libc++_shared.so"},{"buildId":"1e4324525c32df80ae4613d9f2a0210d","sha256":"3786907c69ee6a927532f08db287b3fa0e7c5faa0a2af4ba7f5f4e35603fdecd","file":"libmetatagwrapper.so","source":"/Volumes/d/18pm_camera/work/18pro-to-17pro-ksu/evidence/leica-moment-nezha28/resume-20261009/original-asd/source/odm/lib64/libmetatagwrapper.so","path":"/data/vendor/camera/leica-moment-nezha28/official-asd/lib/libmetatagwrapper.so"},{"buildId":"ebd51c2b34f7fbb6e49347c8c6135d028c1eaadd","sha256":"8eb472835eedfea65a072b4a785552619c7a91a79008adcf5ab0e9f254b706d3","file":"libanc_edof_checker.so","source":"/Volumes/d/18pm_camera/work/18pro-to-17pro-ksu/evidence/leica-moment-nezha28/resume-20261009/original-asd/source/odm/lib64/libanc_edof_checker.so","path":"/data/vendor/camera/leica-moment-nezha28/official-asd/lib/libanc_edof_checker.so"},{"buildId":"9580149083a71e57befab03181348b79c8c9e363","sha256":"acfea4940f2100603c06533ee440855afe2fc121bc48f27e83bc9b9a93630f07","file":"libmialgo_cls.so","source":"/Volumes/d/18pm_camera/work/18pro-to-17pro-ksu/evidence/leica-moment-nezha28/resume-20261009/original-asd/source/odm/lib64/libmialgo_cls.so","path":"/data/vendor/camera/leica-moment-nezha28/official-asd/lib/libmialgo_cls.so"},{"buildId":"0d7229da5ca0cc1374428cbfc9526d73967b0cf6","sha256":"ef8ae87ea5fecfc6f62b5429785cf529f8d8d6def592f1e523a7a11d235aa9f7","file":"libmialgo_sd.so","source":"/Volumes/d/18pm_camera/work/18pro-to-17pro-ksu/evidence/leica-moment-nezha28/resume-20261009/original-asd/source/odm/lib64/libmialgo_sd.so","path":"/data/vendor/camera/leica-moment-nezha28/official-asd/lib/libmialgo_sd.so"},{"buildId":"26374d54269a8ab00804dfd2957dcbd0255a6178","sha256":"ff08e7f4e46af7d5e6a388aa50087f6666786c1f3e48e3b947b2a8230a6f8b0a","file":"libmismartae.so","source":"/Volumes/d/18pm_camera/work/18pro-to-17pro-ksu/evidence/leica-moment-nezha28/resume-20261009/original-asd/source/odm/lib64/libmismartae.so","path":"/data/vendor/camera/leica-moment-nezha28/official-asd/lib/libmismartae.so"},{"buildId":"b93301d81b95488f1c2bca6aec49c39874f53b1f","sha256":"8a4a9b1dc7eb8ac1419bf344b28d8f0c0f59647586e61a8dd81a31a423e2406b","file":"libaiassistae.so","source":"/Volumes/d/18pm_camera/work/18pro-to-17pro-ksu/evidence/leica-moment-nezha28/resume-20261009/original-asd/source/odm/lib64/libaiassistae.so","path":"/data/vendor/camera/leica-moment-nezha28/official-asd/lib/libaiassistae.so"},{"buildId":"b4dc5c80f97a75381bf0be63e5a42eaa58df3234","sha256":"8b77d5a71c627d8e683cbb246da391691c740539d0a8bb736e8efc868ee2249b","file":"libmage.so","source":"/Volumes/d/18pm_camera/work/18pro-to-17pro-ksu/evidence/leica-moment-nezha28/resume-20261009/original-asd/source/odm/lib64/libmage.so","path":"/data/vendor/camera/leica-moment-nezha28/official-asd/lib/libmage.so"},{"buildId":"8085dd2a77246b371f2c457983fb2fcc","sha256":"f44f000df10b3dd881ea2cdf3b9f4a8fa49501d990babb110ea49574dda6e18c","file":"com.xiaomi.plugin.asd.so","source":"/Volumes/d/18pm_camera/work/18pro-to-17pro-ksu/src/nezha28-native/odm/lib64/camera/preloadplugins/com.xiaomi.plugin.asd.so","path":"/data/vendor/camera/leica-moment-nezha28/official-asd/lib/com.xiaomi.plugin.asd.so","vptr":674320,"connect":213848,"connectHead":"3f2303d5fd7bbea9f30b00f9fd030091","creator":{"va":427164,"head":"3f2303d5fd7bbea9f44f01a9fd030091"},"canonical":"com.xiaomi.plugin.asd","alias":"com.xiaomi.plugin.asd.nezha28","filterImports":[]}]},{"name":"raw_original_100","directory":"/data/vendor/camera/leica-moment-nezha28/raw-original-100","files":[{"buildId":"13e90fec51f16a33f5369c7ebef5ef7b","sha256":"5648220c31685ccec6a3093317b95fd89c9d3acc680a181a3408bf9b2683732e","file":"libcom.xiaomi.debug.so","source":"/Volumes/d/18pm_camera/work/18pro-to-17pro-ksu/src/nezha28-native/odm/lib64/libcom.xiaomi.debug.so","path":"/data/vendor/camera/leica-moment-nezha28/raw-original-100/tele-sensor/libcom.xiaomi.debug.so"},{"file":"libharbo.so","sha256":"68be9d011405c4bf442838c8938a3c31232dc5df29bc37a2b169f3cfd802c93d","buildId":"6ca2d284982f2a860f4dfc8f9d2ea766a3b783b9","path":"/data/vendor/camera/leica-moment-nezha28/raw-original-100/libharbo.so"},{"file":"libLMSceneSeg.so","sha256":"a188a67e9871472f3239ecc5e8d7803bcdcc691a43e3101c3ba82a8141f30457","buildId":"7f56e70fc5521aef9a98323a3e8e3e0a43d48ef2","path":"/data/vendor/camera/leica-moment-nezha28/raw-original-100/libLMSceneSeg.so"},{"file":"libmialgo_rawhdr_jdd.so","sha256":"dfff3c4c96a97a16911ca7a85f6be230b3689eb38ae7730b8bea49af82183554","buildId":"ba468c294821574255ef9d493a332099e18f1881","path":"/data/vendor/camera/leica-moment-nezha28/raw-original-100/libmialgo_rawhdr_jdd.so"},{"file":"libmialgo_hdsr_sr.so","sha256":"f323c95e7ddcf420a27b6ddb13b2651f64176498f0c88990013103f5c82676e4","buildId":"9981c82ca9f85707d462979a94594ce2bb0803f2","path":"/data/vendor/camera/leica-moment-nezha28/raw-original-100/libmialgo_hdsr_sr.so"},{"buildId":"30a77eba1fd9e6748a2dcd3c5a21d227","sha256":"efbaf7a0beb686deef8a7e6e675496a1d1521f088c679da8c354afc7d8cf1d0d","file":"com.xiaomi.camdfx.so","source":"/Volumes/d/18pm_camera/work/18pro-to-17pro-ksu/src/nezha28-native/odm/lib64/com.xiaomi.camdfx.so","path":"/data/vendor/camera/leica-moment-nezha28/raw-original-100/com.xiaomi.camdfx.so"},{"buildId":"a67b73b3d244244eacee5d4946f14208","sha256":"7702b28fd8c0a6f028b6e2871662a46e4603a7fe23edffe6b7c154af34a4c2cc","file":"libcom.xiaomi.cam.miexifmgr.so","source":"/Volumes/d/18pm_camera/work/18pro-to-17pro-ksu/src/nezha28-native/odm/lib64/libcom.xiaomi.cam.miexifmgr.so","path":"/data/vendor/camera/leica-moment-nezha28/raw-original-100/libcom.xiaomi.cam.miexifmgr.so"},{"buildId":"faff3a507688513ef504fdcd9c23c1f8706a2657","sha256":"b2e24f4f7e1799ef3b82ce2fbf2e3fffdad1ac0b5e208676ba3aafac0ca95734","file":"libmialgo_utils.so","source":"/Volumes/d/18pm_camera/work/18pro-to-17pro-ksu/src/nezha28-native/odm/lib64/libmialgo_utils.so","path":"/data/vendor/camera/leica-moment-nezha28/raw-original-100/libmialgo_utils.so"},{"buildId":"b59c1a29ec7cd0622cd505fb0ff29f2a84cdfcfd","sha256":"abe5582460887e28241ffd2da1fcbdb62d324eafbf4e100d36b6d2e8648cdbca","file":"libmi_mfnr_raw.so","source":"/Volumes/d/18pm_camera/work/18pro-to-17pro-ksu/src/nezha28-native/odm/lib64/libmi_mfnr_raw.so","path":"/data/vendor/camera/leica-moment-nezha28/raw-original-100/libmi_mfnr_raw.so"},{"buildId":"4f4ff6a1e55fa6c8ab7daa69472929b98d0dfe6f","sha256":"4d0f38a8cd741be547c706efb1d6f6971e6da9c27fffad2c5ad9571268725f36","file":"libmialgo_rawembedder.so","source":"/Volumes/d/18pm_camera/work/18pro-to-17pro-ksu/src/nezha28-native/odm/lib64/libmialgo_rawembedder.so","path":"/data/vendor/camera/leica-moment-nezha28/raw-original-100/libmialgo_rawembedder.so"},{"buildId":"8493b54a9e9b5b665a3903df240ffeb810809396","sha256":"5e8961c54061a00e0221b3461ef5c847ba97f3b82e3b5d9fb77f2fab16630512","file":"libmialgo_ainr_jdd.so","source":"/Volumes/d/18pm_camera/work/18pro-to-17pro-ksu/src/nezha28-native/odm/lib64/libmialgo_ainr_jdd.so","path":"/data/vendor/camera/leica-moment-nezha28/raw-original-100/libmialgo_ainr_jdd.so"},{"buildId":"eff645442a81cc3829e03230b1b571097013089e","sha256":"3e2ce668207b985e22fc44114e51b13a0c78c18f9fb8354f8c2799a559516a9a","file":"libmialgo_ainr_ll.so","source":"/Volumes/d/18pm_camera/work/18pro-to-17pro-ksu/src/nezha28-native/odm/lib64/libmialgo_ainr_ll.so","path":"/data/vendor/camera/leica-moment-nezha28/raw-original-100/libmialgo_ainr_ll.so"},{"buildId":"3a38120c601401c00bcc8ef4d8f82f257226422f","sha256":"4d4cd95448c63576095e9848d9643cf4366f7df8e08eb317653288cef0f54836","file":"libmialgo_aisp.so","source":"/Volumes/d/18pm_camera/work/18pro-to-17pro-ksu/src/nezha28-native/odm/lib64/libmialgo_aisp.so","path":"/data/vendor/camera/leica-moment-nezha28/raw-original-100/libmialgo_aisp.so"},{"buildId":"2f5d26338e0ae2b63cf0110aa4d2fbb8","sha256":"fc51c58826bb55557dcbb1f74bc2b8c35e1cc293cc01cdbdf0e8e6d680c333ef","file":"liblegendmsg.so","source":"/Volumes/d/18pm_camera/work/18pro-to-17pro-ksu/src/nezha28-native/odm/lib64/liblegendmsg.so","path":"/data/vendor/camera/leica-moment-nezha28/raw-original-100/liblegendmsg.so"},{"buildId":"4ce3594706ef1905483e91f605432e04","sha256":"5b4f8167d5ecab5954ad39d869b236f08e9fe2f521163fc0f7cc2ae79a863010","file":"libaispalgoprocessor.so","source":"/Volumes/d/18pm_camera/work/18pro-to-17pro-ksu/src/nezha28-native/odm/lib64/libaispalgoprocessor.so","path":"/data/vendor/camera/leica-moment-nezha28/raw-original-100/libaispalgoprocessor.so"},{"buildId":"53a18ba9a32915174d71b62e06d99180","sha256":"fa63e66846bafbb32b756a71b3e6cc87cabf1fdfba9859f3c81345d41575ddc8","file":"com.xiaomi.plugin.jpegrAggr.so","source":"/Volumes/d/18pm_camera/work/18pro-to-17pro-ksu/src/nezha28-native/odm/lib64/camera/plugins/com.xiaomi.plugin.jpegrAggr.so","path":"/data/vendor/camera/leica-moment-nezha28/raw-original-100/com.xiaomi.plugin.jpegrAggr.so","connect":98844,"connectHead":"3f2303d5fd7bbea9f30b00f9fd030091","vptr":231424,"canonical":"com.xiaomi.plugin.jpegrAggr","alias":"com.xiaomi.plugin.jpegrAggr.nezha28","creator":{"va":170520,"head":"3f2303d5fd7bbea9f44f01a9fd030091"},"filterImports":[]},{"buildId":"d575eee6a1ea9bd83fb2ff5e3bc61f32","sha256":"0ccb5e69345ff4428f99212ee366d27cf95c297696da8b069363888539d5939e","file":"com.xiaomi.plugin.mialgoallinone.so","source":"/Volumes/d/18pm_camera/work/18pro-to-17pro-ksu/src/nezha28-native/odm/lib64/camera/dynamicplugins/com.xiaomi.plugin.mialgoallinone.so","path":"/data/vendor/camera/leica-moment-nezha28/raw-original-100/com.xiaomi.plugin.mialgoallinone.so","connect":150240,"connectHead":"3f2303d5fd7bbea9f30b00f9fd030091","vptr":461280,"canonical":"com.xiaomi.plugin.mialgoallinone","alias":"com.xiaomi.plugin.mialgoallinone.nezha28","creator":{"va":291284,"head":"3f2303d5fd7bbea9f30b00f9fd030091"},"filterImports":[]}]}],"utils":{"buildId":"38901992031c2fd9a124c8ea8c6a9853","sha256":"6f0a08d71f205bdc5da4d813de9eccba32fafa3bc812b1e59af1f99752cbaf72","ctor":{"va":178124,"head":"5f2403d5e80300aae90300aa1f1400f9"},"register":{"va":180200,"head":"3f2303d5ff0302d1fd7b04a9f85f05a9"},"confirm":{"va":182368,"head":"3f2303d5ff8302d1fd7b04a9fc6f05a9"},"providers":{"va":180480,"head":"3f2303d5fd7bbea9f30b00f9fd030091"},"type":108072,"version":108096,"lowest":108100},"engine":{"buildId":"175e331d07f597f7defe6f351e59dc49","sha256":"bf5cceed1128e6797aae29b33cecb53373120cdef0f8b6b86b75af5b761c078d","node":{"va":901600,"head":"3f2303d5ff8305d1e9230f6dfd7b10a9"},"factory":{"va":1775968,"head":"3f2303d5ff0305d1fd7b0ea9fc6f0fa9"}},"m9":{"buildId":"610bba80296baa57f128bbc721436157","sha256":"5febdb53e695ee41dcd2f12a92fbb1f2bf17c31e2b78be1e812f8ae776782c15","vptr":67472,"path":"/data/vendor/camera/leica-moment-nezha28/m9-runtime/lib/com.xiaomi.plugin.legendST.so","file":"com.xiaomi.plugin.legendST.so","canonical":"com.xiaomi.plugin.legendST","alias":"com.xiaomi.plugin.legendST.nezha28","connect":33120,"connectHead":"3f2303d5fd7bbea9f30b00f9fd030091","creator":{"va":48584,"head":"3f2303d5ff4301d1fd7b02a9f65703a9"},"filterImports":[]},"root":"/data/vendor/camera/leica-moment-nezha28/isolated-v84"};
'use strict';
// Explicit load only. Original DSOs and native ProviderManager constructors own providers.
const privateFactoryRetained=[],privateFactoryHandles=[],privateFactoryProviders=new Map();
let privateFactoryLoaded=false,privateFactoryAttempted=false;
let privateFactoryRouteEntries=null;
let privateFactoryManagerEntries=null;
const privateFactoryScopes=new Map(),privateFactoryHooks=[];let auditScopes=0;const auditLog=new NativeFunction(Module.getGlobalExportByName("__android_log_write"),"int",["int","pointer","pointer"]);const auditTag=Memory.allocUtf8String("LeicaScopeAudit");
function privateFactoryChoice(scope,name){return m10rBokehPolicy.factoryChoice(scope,name);}
function privateFactoryHex(p,n){return Array.from(new Uint8Array(p.readByteArray(n)),b=>b.toString(16).padStart(2,'0')).join('');}
function privateFactoryId(m){
 const b=m.base;if(b.readU32()!==0x464c457f||b.add(4).readU8()!==2||b.add(5).readU8()!==1)throw Error('ELF64 LE');
 const off=Number(b.add(32).readU64()),size=b.add(54).readU16(),count=b.add(56).readU16();
 if(off>4096||size!==56||count>32)throw Error('ELF headers bound');
 for(let i=0;i<count;i++){
  const ph=b.add(off+i*size);if(ph.readU32()!==4)continue;
  const va=Number(ph.add(16).readU64()),n=Number(ph.add(40).readU64());if(n>4096)throw Error('ELF note bound');
  for(let j=0;j+12<=n;){
   const p=b.add(va+j),a=p.readU32(),d=p.add(4).readU32(),t=p.add(8).readU32(),next=12+((a+3)&~3)+((d+3)&~3);
   if(next<12||next>n-j)throw Error('ELF malformed note');
   if(t===3&&a===4&&p.add(12).readU32()===0x00554e47&&d>=8&&d<=32)return privateFactoryHex(p.add(16),d);
   j+=next;
  }
 }
 throw Error('Build ID absent');
}
function privateFactoryModule(path,id){
 const modules=Process.enumerateModules().filter(m=>m.path===path);
 if(modules.length!==1||privateFactoryId(modules[0])!==id)throw Error('Private module identity '+JSON.stringify({path,expected:id,found:Process.enumerateModules().filter(m=>m.name===path.split('/').pop()).map(m=>({path:m.path,id:privateFactoryId(m)}))}));
 return modules[0];
}
const privateFactoryThunkWords=[0xa9bf47f0,0xd53b4210,0xf81f0ff0,0x71000d1f,0x52800031,0x1a880231,0x39009a71,0xf84107f0,0xd51b4210,0xa8c147f0];
const privateFactoryProjectionThunks=[];
const privateFactoryProjectionSites=[];
const privateFactoryProjection={installed:false,restored:false,patchWidth:4,thunkBytes:44};
function privateFactoryBranchWord(from,to){
 const limit=ptr(0x07ffffff),lo=from.sub(limit),hi=from.add(limit);
 if(to.compare(lo)<0||to.compare(hi)>0)throw Error('AArch64 B target outside signed range');
 const delta=to.sub(from).toInt32();
 if((delta&3)!==0||delta< -0x08000000||delta>0x07fffffc)throw Error('AArch64 B target out of range');
 return (0x14000000|((delta>>2)&0x03ffffff))>>>0;
}
function privateFactoryProjectionWordBytes(word){return [word&255,(word>>>8)&255,(word>>>16)&255,(word>>>24)&255];}
function privateFactoryProjectionSnapshot(){return {installed:privateFactoryProjection.installed,restored:privateFactoryProjection.restored,patchWidth:privateFactoryProjection.patchWidth,sites:privateFactoryProjectionSites.length,thunksRetainedUntilProviderExit:privateFactoryProjectionThunks.length};}
function privateFactoryInstallMileicaProjection(m){
 if(!m10rBokehPolicy.enabled)return;
 const path='/data/vendor/camera/leica-moment-nezha28/isolated-v84/nezha28/com.xiaomi.plugin.mileicafilter.so';
 if(m.path!==path||privateFactoryId(m)!=='60ccc9ca97a4613ab439501e5c67698f')throw Error('mileicafilter source identity');
 const entries=[
  {name:'initialize',entry:0xc620,head:'3f2303d5fd7bbaa9fc0b00f9fa6702a9',block:0xc780,local:'880000b4e81f40f908014039689a0039',store:0xc78c},
  {name:'isEnabled',entry:0xd714,head:'3f2303d5ffc302d1fd7b07a9f74300f9',block:0xd798,local:'880000b4a8835ef808014039689a0039',store:0xd7a4}
 ];
 for(const e of entries){
  if(privateFactoryHex(m.base.add(e.entry),16)!==e.head||privateFactoryHex(m.base.add(e.block),16)!==e.local||privateFactoryHex(m.base.add(e.store),4)!=='689a0039')throw Error('mileicafilter instruction guard '+e.name);
 }
 const pageSize=Process.pageSize,site0=m.base.add(entries[0].store),page=Memory.alloc(pageSize,{near:site0,maxDistance:0x07ffffff});
 if(page.isNull()||page.and(ptr(pageSize-1)).toUInt32()!==0)throw Error('near thunk allocation/alignment');
 if(!Memory.protect(page,pageSize,'rw-'))throw Error('thunk writable protection');
 const rows=entries.map((e,index)=>{
  const site=m.base.add(e.store),thunk=page.add(index*64),words=privateFactoryThunkWords.slice();
  words.push(privateFactoryBranchWord(thunk.add(40),site.add(4)));
  const bytes=[];for(const word of words)bytes.push(...privateFactoryProjectionWordBytes(word));
  const siteBranch=privateFactoryBranchWord(site,thunk),original=privateFactoryHex(site,4);
  return {name:e.name,site,thunk,original,branch:privateFactoryProjectionWordBytes(siteBranch),branchHex:privateFactoryProjectionWordBytes(siteBranch).map(x=>x.toString(16).padStart(2,'0')).join(''),bytes,thunkHex:bytes.map(x=>x.toString(16).padStart(2,'0')).join(''),applied:false};
 });
 const end=Math.max(...rows.map(r=>r.thunk.sub(page).toUInt32()+r.bytes.length));
 const image=new Uint8Array(end);for(const r of rows)image.set(r.bytes,r.thunk.sub(page).toUInt32());
 Memory.patchCode(page,end,p=>p.writeByteArray(image));
 if(!Memory.protect(page,pageSize,'r-x'))throw Error('thunk executable protection');
 for(const r of rows){
  if(privateFactoryHex(r.thunk,r.bytes.length)!==r.thunkHex)throw Error('thunk bytes mismatch '+r.name);
  privateFactoryBranchWord(r.site,r.thunk);privateFactoryBranchWord(r.thunk.add(40),r.site.add(4));
 }
 privateFactoryProjectionThunks.push(page);privateFactoryRetained.push(page);privateFactoryProjectionSites.push(...rows);
 try{
  for(const r of rows){
   if(privateFactoryHex(r.site,4)!==r.original)throw Error('store changed before patch '+r.name);
   Memory.patchCode(r.site,4,p=>p.writeByteArray(r.branch));
   if(privateFactoryHex(r.site,4)!==r.branchHex)throw Error('4-byte branch patch mismatch '+r.name);
   r.applied=true;
  }
 }catch(error){privateFactoryRestoreMileicaProjection();throw error;}
 privateFactoryProjection.installed=true;
 send({event:'mileicafilter-selector-thunks-ready',path:m.path,buildId:'60ccc9ca97a4613ab439501e5c67698f',sites:['0xc78c','0xd7a4'],patchWidth:4,thunkBytes:44,nearBranchLimit:0x07ffffff});
}
function privateFactoryRestoreMileicaProjection(){
 let restored=0;
 for(const r of privateFactoryProjectionSites.slice().reverse()){
  const now=privateFactoryHex(r.site,4);
  if(now===r.original){r.applied=false;continue;}
  if(now!==r.branchHex)throw Error('projection restore site mismatch '+r.name);
  Memory.patchCode(r.site,4,p=>p.writeByteArray([0x68,0x9a,0x00,0x39]));
  if(privateFactoryHex(r.site,4)!==r.original)throw Error('projection restore verify '+r.name);
  r.applied=false;restored++;
 }
 privateFactoryProjection.restored=true;
 return {restored,sites:privateFactoryProjectionSites.length,thunksRetainedUntilProviderExit:privateFactoryProjectionThunks.length,providerRestartBeforeScriptUnload:true};
}
function privateFactoryGuard(m,spec){
 const p=m.base.add(spec.va);if(privateFactoryHex(p,16)!==spec.head)throw Error('Entry guard '+spec.va.toString(16));return p;
}
function privateFactoryText(s){const p=Memory.allocUtf8String(s);privateFactoryRetained.push(p);return p;}
const privateFactoryLegendAggregateSpec={
 path:'/data/vendor/camera/leica-moment-nezha28/raw-original-100/com.xiaomi.plugin.jpegrAggr.so',
 buildId:'53a18ba9a32915174d71b62e06d99180',
 entries:[
  {name:'parse',entry:0x2306c,head:'3f2303d5ff8302d1fd7b04a9',returnAddress:0x1c6fc},
  {name:'add',entry:0x23d3c,head:'3f2303d5ff8304d1fd7b0ca9',returnAddress:0x1dee4}
 ]
};
const privateFactoryLegendAggregateStats={armed:false};
const privateFactoryLegendAggregateHandles=[];
let privateFactoryLegendAggregateLogCount=0;
function privateFactoryLegendAggregateCount(key){
 const value=privateFactoryLegendAggregateStats[key]||0;
 if(value<65535)privateFactoryLegendAggregateStats[key]=value+1;
}
function privateFactoryLegendAggregateLog(event,name,reason){
 if(privateFactoryLegendAggregateLogCount>=8)return;
 privateFactoryLegendAggregateLogCount++;
 send({event,name,reason:reason||null,scope:'Info[0]:3->1->3'});
}
function privateFactoryLegendAggregateSnapshot(){
 return Object.assign({},privateFactoryLegendAggregateStats,{hooksAttached:privateFactoryLegendAggregateHandles.length,logCount:privateFactoryLegendAggregateLogCount});
}
function privateFactoryLegendInfoWritable(info){
 try{
  if(!info||info.isNull())return false;
  const range=Process.findRangeByAddress(info);
  return !!range&&range.protection.includes('r')&&range.protection.includes('w')&&
   info.compare(range.base)>=0&&info.add(2).compare(range.base.add(range.size))<=0;
 }catch(_){return false;}
}
function privateFactoryLegendProjectEntry(info,exactCaller,writable){
 if(!exactCaller)return {reason:'caller'};
 if(!writable||!info||info.isNull())return {reason:'info'};
 const mode=info.readU8();
 if(mode!==3)return {reason:'mode',mode};
 const valid=info.add(1).readU8();
 if((valid&1)!==1)return {reason:'valid',valid};
 info.writeU8(1);
 if(info.readU8()!==1)return {reason:'projection-write'};
 return {projected:true,info,valid};
}
function privateFactoryLegendProjectLeave(scope){
 if(!scope||scope.projected!==true)return {restored:false,reason:'not-projected'};
 const mode=scope.info.readU8();
 if(mode!==1)return {restored:false,reason:'mode-changed',mode};
 scope.info.writeU8(3);
 const restored=scope.info.readU8()===3;
 return {restored,reason:restored?'restored':'restore-readback'};
}
function privateFactoryInstallLegendAggregate(m){
 const s=privateFactoryLegendAggregateSpec;
 if(!m10rBokehPolicy.enabled||m.path!==s.path||privateFactoryId(m)!==s.buildId)throw Error('jpegrAggr exact source identity');
 const entries=s.entries.map(e=>{
  if(e.entry+12>m.size||privateFactoryHex(m.base.add(e.entry),12)!==e.head)throw Error('jpegrAggr entry head '+e.name);
  const range=Process.findRangeByAddress(m.base.add(e.entry));
  if(!range||!range.protection.includes('x')||m.base.add(e.entry+12).compare(range.base.add(range.size))>0)throw Error('jpegrAggr executable mapping '+e.name);
  return {spec:e,address:m.base.add(e.entry),returnAddress:m.base.add(e.returnAddress)};
 });
 try{
  for(const e of entries){
   const name=e.spec.name;
   privateFactoryLegendAggregateHandles.push(Interceptor.attach(e.address,{
    onEnter(args){
     this.jpegrInfoScope=null;
     try{
      const exactCaller=!!this.returnAddress&&this.returnAddress.equals(e.returnAddress);
      const info=args[3];
      const result=privateFactoryLegendProjectEntry(info,exactCaller,exactCaller&&privateFactoryLegendInfoWritable(info));
      if(!result.projected){
       const reason=result.reason||'unknown';
       privateFactoryLegendAggregateCount(name+'Rejected'+reason.charAt(0).toUpperCase()+reason.slice(1));
       return;
      }
      this.jpegrInfoScope=result;
      privateFactoryLegendAggregateCount(name+'Projected');
      privateFactoryLegendAggregateLog('jpegr-legend-info-projected',name);
     }catch(error){privateFactoryLegendAggregateCount(name+'EntryErrors');privateFactoryLegendAggregateLog('jpegr-legend-info-entry-error',name,String(error));}
    },
    onLeave(){
     if(!this.jpegrInfoScope)return;
     try{
      const result=privateFactoryLegendProjectLeave(this.jpegrInfoScope);
      if(result.restored){privateFactoryLegendAggregateCount(name+'Restored');privateFactoryLegendAggregateLog('jpegr-legend-info-restored',name);}
      else{privateFactoryLegendAggregateCount(name+'RestoreErrors');privateFactoryLegendAggregateLog('jpegr-legend-info-restore-error',name,result.reason);}
     }catch(error){privateFactoryLegendAggregateCount(name+'RestoreErrors');privateFactoryLegendAggregateLog('jpegr-legend-info-restore-error',name,String(error));}
     finally{this.jpegrInfoScope=null;}
    }
   }));
  }
 }catch(error){
  for(const handle of privateFactoryLegendAggregateHandles.splice(0).reverse())try{handle.detach();}catch(_){}
  throw error;
 }
 privateFactoryLegendAggregateStats.armed=true;
 send({event:'jpegr-legend-info-hooks-ready',path:m.path,buildId:s.buildId,entries:s.entries.map(e=>({name:e.name,entry:'0x'+e.entry.toString(16),returnAddress:'0x'+e.returnAddress.toString(16)})),metadataByte3Unchanged:true});
}
function privateFactoryStopLegendAggregate(){
 let detached=0,errors=0;
 for(const handle of privateFactoryLegendAggregateHandles.splice(0).reverse())try{handle.detach();detached++;}catch(_){errors++;}
 privateFactoryLegendAggregateStats.armed=false;
 if(errors)privateFactoryLegendAggregateCount('detachErrors');
 return Object.assign(privateFactoryLegendAggregateSnapshot(),{detached,detachErrors:errors,providerRestartBeforeUnload:true});
}
function privateFactoryLoad(){
 if(privateFactoryAttempted)throw Error('Load attempted already; restart provider before retry');
 privateFactoryAttempted=true;
 const u=isolatedFactorySpec.utils,utils=privateFactoryModule('/odm/lib64/libcom.xiaomi.pluginutils.so',u.buildId);
 const ctor=new NativeFunction(privateFactoryGuard(utils,u.ctor),'void',['pointer']);
 const register=new NativeFunction(privateFactoryGuard(utils,u.register),'void',['pointer','pointer','uint','uint']);
 const confirm=new NativeFunction(privateFactoryGuard(utils,u.confirm),'bool',['pointer']);
 const providers=new NativeFunction(privateFactoryGuard(utils,u.providers),'pointer',['pointer','pointer']);
 const type=utils.base.add(u.type),version=utils.base.add(u.version).readU32(),lowest=utils.base.add(u.lowest).readU32();
 const engine=privateFactoryModule('/odm/lib64/libmialgoengine.so',isolatedFactorySpec.engine.buildId);
 const meta=privateFactoryModule('/odm/lib64/libcom.xiaomi.metadatautils.so','3c38d5e1c4299ddc32bd8cd950c967ff');
 privateFactoryRouteEntries={engine,node:privateFactoryGuard(engine,isolatedFactorySpec.engine.node),
  factory:privateFactoryGuard(engine,isolatedFactorySpec.engine.factory),
  find:privateFactoryGuard(meta,{va:0xdf30,head:'3f2303d5ff0301d1fd7b01a9f51300f9'})};
 if(privateFactoryHex(type,24)!=='18506c7567696e577261706572'+'00'.repeat(11)||version!==1||lowest!==1)
  throw Error('Original provider contract '+JSON.stringify({type:privateFactoryHex(type,24),version,lowest}));
 privateFactoryManagerEntries={ctor,register,confirm,providers,type,version,lowest};
 const libdl=Module.load('libdl_android.so');
 const create=new NativeFunction(libdl.getExportByName('android_create_namespace'),'pointer',['pointer','pointer','pointer','uint64','pointer','pointer']);
 const link=new NativeFunction(libdl.getExportByName('android_link_namespaces'),'bool',['pointer','pointer','pointer']);
 const load=new NativeFunction(Module.getGlobalExportByName('android_dlopen_ext'),'pointer',['pointer','int','pointer']);
 const error=new NativeFunction(Module.getGlobalExportByName('dlerror'),'pointer',[]);
 const shared=['libc.so','libm.so','libdl.so','liblog.so','libz.so','libcutils.so','libutils.so','libcamera_metadata.so',
  'libcom.xiaomi.pluginutils.so','libcom.xiaomi.metadatautils.so','libcom.xiaomi.debug.so','com.xiaomi.camdfx.so',
  'libcamlog.so','libcom.xiaomi.cam.miexifmgr.so','libpostprocinfo.so','libhardware.so','libtinyxml2.so',
  'libfastmessage.so','libmicamera_hal_core.so','libmicamera_adapter.so','libcom.xiaomi.offcamadapter.so','libc++.so','libc++_shared.so','libOpenCL.so','libmpbase.so',
  'libnativewindow.so','libui.so','libEGL.so','libGLESv3.so','libcameraopt_stub.so',
  'libsync.so','libhidlbase.so','libhidltransport.so','libbase.so','libmicamGlobalPool.so','libutilscallstack.so','libcameraopt.so','libGLESv2.so','libcdsprpc.so','libQnnHtp.so','libQnnSystem.so','libQnnHtpV81Stub.so','libQnnHtpPrepare.so','libSNPE.so','libion.so','libdmabufheap.so','libprotobuf-cpp-lite-21.12.so','libprotobuf-cpp-full-21.12.so','libmetatagwrapper.so','libjpeg.so','libexif.so','libimage_io.so','libultrahdr.so','libcrypto.so','libssl.so','libcom.xiaomi.threadpool.so','libabnormal_img_dectect.so','libcamera.xiaomi.catchlog.so'];
 const results=[];
 for(const group of isolatedFactorySpec.groups){
  const ns=create(privateFactoryText('leica_isolated_'+group.name),privateFactoryText(group.directory),privateFactoryText(''),1,privateFactoryText(group.directory),ptr(0));
  if(ns.isNull()||!link(ns,ptr(0),privateFactoryText(shared.filter(name=>!group.files.some(file=>file.file===name)).join(':'))))throw Error('Private namespace '+group.name);
  const ext=Memory.alloc(48);ext.writeByteArray(new Uint8Array(48));ext.writeU64(0x200);ext.add(40).writePointer(ns);privateFactoryRetained.push(ext);
  for(const file of group.files){
   const handle=load(privateFactoryText(file.path),2,ext);
   if(handle.isNull()){const e=error();throw Error('Load '+file.path+': '+(e.isNull()?'unknown':e.readCString()));}
   privateFactoryHandles.push(handle);
   const m=privateFactoryModule(file.path,file.buildId);
    if(group.name==='nezha28'&&file.file==='com.xiaomi.plugin.mileicafilter.so')privateFactoryInstallMileicaProjection(m);
    if(group.name==='raw_original_100'&&file.file==='com.xiaomi.plugin.jpegrAggr.so')privateFactoryInstallLegendAggregate(m);
   if(group.name==='raw_original_100'&&file.file==='libmialgo_hdsr_sr.so'){
    // Runtime relocation evidence exists only for pandora-os4020; other exact profiles remain host-only candidates.
    // This hook runs after dlopen constructors return and before camera algorithm initialization.
    const harboOld='/odm/etc/camera/harbo_sr_config.json',harboNew='/data/vendor/lc/harbo.json',harboRva=0x2b0b99;
    if(file.path!=='/data/vendor/camera/leica-moment-nezha28/raw-original-100/libmialgo_hdsr_sr.so'||file.buildId!=='9981c82ca9f85707d462979a94594ce2bb0803f2'||file.sha256!=='f323c95e7ddcf420a27b6ddb13b2651f64176498f0c88990013103f5c82676e4')throw Error('Private Harbo module contract');
    const harboLength=harboOld.length+1;
    if(harboRva+harboLength>m.size)throw Error('Private Harbo RVA outside module');
    const harbo=m.base.add(harboRva),harboRange=Process.findRangeByAddress(harbo);
    if(!harboRange||harboRange.protection!=='r--'||harbo.add(harboLength).compare(harboRange.base.add(harboRange.size))>0)throw Error('Private Harbo rodata mapping guard');
    const harboOldBytes=new Uint8Array(harboLength),harboNewBytes=new Uint8Array(harboLength);
    for(let i=0;i<harboOld.length;i++)harboOldBytes[i]=harboOld.charCodeAt(i);
    for(let i=0;i<harboNew.length;i++)harboNewBytes[i]=harboNew.charCodeAt(i);
    const harboOldHex=Array.from(harboOldBytes,b=>b.toString(16).padStart(2,'0')).join('');
    const harboNewHex=Array.from(harboNewBytes,b=>b.toString(16).padStart(2,'0')).join('');
    if(privateFactoryHex(harbo,harboLength)!==harboOldHex)throw Error('Private Harbo original string guard');
    const harboPage=harbo.and(ptr(-Process.pageSize));
    if(!Memory.protect(harboPage,Process.pageSize,'rw-'))throw Error('Private Harbo rodata protection');
    try{harbo.writeByteArray(harboNewBytes);}finally{if(!Memory.protect(harboPage,Process.pageSize,harboRange.protection))throw Error('Private Harbo protection restore');}
    const harboAfterRange=Process.findRangeByAddress(harbo);
    if(!harboAfterRange||harboAfterRange.protection!==harboRange.protection)throw Error('Private Harbo protection readback');
    if(privateFactoryHex(harbo,harboLength)!==harboNewHex)throw Error('Private Harbo target string readback');
    send({event:'private-harbo-config-relocated',path:harboNew,rva:'0x'+harboRva.toString(16),buildId:'9981c82ca9f85707d462979a94594ce2bb0803f2',expectedSourceSha256:'f323c95e7ddcf420a27b6ddb13b2651f64176498f0c88990013103f5c82676e4',originalBytesVerified:true,targetBytesVerified:true,protectionRestored:harboAfterRange.protection});
    const p=m.base.add(0x18a5fc),old='mialgo_hdsr_config.json';
    if(p.readCString()!==old)throw Error('SR config basename guard');
    const page=p.and(ptr(-Process.pageSize)),protection=Process.findRangeByAddress(p).protection;
    if(!Memory.protect(page,Process.pageSize,'rw-'))throw Error('SR config protection');
    try{p.writeUtf8String('leica_sr_config.json');}finally{Memory.protect(page,Process.pageSize,protection);}
    send({event:'private-sr-original-config',file:'leica_sr_config.json',targetNoiseCalibration:true});
   }
   if(group.name==='nezha28_asd'&&file.file==='com.xiaomi.plugin.asd.so'){
    const adapter=privateFactoryModule('/odm/lib64/libmicamera_adapter.so','d93718a2902f26da56e12c9f8b7c81d3');
    const method=adapter.getExportByName("_ZN7adapter18QcomPrivInfoHolder20asd_get_exptimetableEiPNSt3__16vectorIN8miholder29CaptureExptimeCalculateInfo_tENS1_9allocatorIS4_EEEE");
    if(!adapter.base.add(0xc16a8).readPointer().equals(method))throw Error('Target ASD exposure table slot');
    const site=m.base.add(0x56024);
    if(privateFactoryHex(m.base.add(0x56018),24)!=='e02b40f961b652b9080040f908bd41f9e2e3009100013fd6')throw Error('Source ASD exposure callsite');
    Memory.patchCode(site,4,p=>p.writeByteArray([0x08,0xb5,0x41,0xf9]));
    if(privateFactoryHex(site,4)!=='08b541f9')throw Error('Source ASD exposure slot correction');
    for(const [va,before,after] of [[0x90bd8,'025d8252',[0x02,0x5b,0x82,0x52]],[0x915e0,'085d8252',[0x08,0x5b,0x82,0x52]],[0x9169c,'085d8252',[0x08,0x5b,0x82,0x52]]]){
     const p=m.base.add(va);if(privateFactoryHex(p,4)!==before)throw Error('Source tracker ABI guard');
     Memory.patchCode(p,4,out=>out.writeByteArray(after));
    }
    const model=m.base.add(0x25e3b),page=model.and(ptr(-Process.pageSize)),protection=Process.findRangeByAddress(model).protection;
    if(model.readCString()!=='/odm/etc/camera/scene_cls_model/')throw Error('Original ASD model root');
    if(!Memory.protect(page,Process.pageSize,'rw-'))throw Error('ASD model root protection');
    try{model.writeUtf8String('/data/vendor/camera/lcasdmodels/');}finally{if(!Memory.protect(page,Process.pageSize,protection))throw Error('ASD model root restore');}
    send({event:'original-asd-tracker-abi-fixed',targetPayloadBytes:4824,sourceConsumedHeaderBytes:24,sourceLabelMathUnchanged:true,modelRoot:model.readCString()});
    send({event:'original-asd-exposure-slot-fixed',sourceSlot:0x378,targetSlot:0x368,algorithmChanged:false});
   }
   if(group.name==='nezha28_asd'){
    for(const row of [{"file": "libmismartae.so", "va": 5406765, "before": "/odm/etc/camera/", "after": "/data/vendor/lc/"}, {"file": "libaiassistae.so", "va": 221135, "before": "/odm/etc/camera/aiassistae_Albedo.json", "after": "/data/vendor/lc/aiassistae_Albedo.json"}, {"file": "libaiassistae.so", "va": 221198, "before": "/odm/etc/camera/model_aiaealbedo.minn", "after": "/data/vendor/lc/model_aiaealbedo.minn"}, {"file": "com.xiaomi.plugin.asd.so", "va": 155068, "before": "/odm/etc/camera/sceneDetection.xml", "after": "/data/vendor/lc/sceneDetection.xml"}, {"file": "com.xiaomi.plugin.asd.so", "va": 155103, "before": "/odm/etc/camera/xiaomiSceneDetection.xml", "after": "/data/vendor/lc/xiaomiSceneDetection.xml"}, {"file": "com.xiaomi.plugin.asd.so", "va": 155144, "before": "/odm/etc/camera/asdConfig.json", "after": "/data/vendor/lc/asdConfig.json"}]){
     if(row.file!==file.file)continue;
     const p=m.base.add(row.va),page=p.and(ptr(-Process.pageSize)),protection=Process.findRangeByAddress(p).protection;
     if(p.readCString()!==row.before)throw Error('Original ASD config root guard '+row.before);
     if(protection.includes('x'))Memory.patchCode(p,row.after.length+1,out=>out.writeUtf8String(row.after));
     else{
      if(!Memory.protect(page,Process.pageSize,'rw-'))throw Error('ASD config protection');
      try{p.writeUtf8String(row.after);}finally{if(!Memory.protect(page,Process.pageSize,protection))throw Error('ASD config restore');}
     }
     if(p.readCString()!==row.after)throw Error('ASD config path verification');
     send({event:'original-asd-config-root',file:row.file,path:row.after,configurationChanged:false});
    }
   }
   if(!file.alias)continue;
   const manager=Memory.alloc(48);manager.writeByteArray(new Uint8Array(48));privateFactoryRetained.push(manager);ctor(manager);
   register(manager,type,version,lowest);
   const empty=providers(manager,type);
   if(empty.isNull()||empty.add(16).readU64().toString()!=='0')throw Error('Original register type '+file.file);
   const connect=new NativeFunction(privateFactoryGuard(m,{va:file.connect,head:file.connectHead}),'bool',['pointer']);
   if(!connect(manager)||!confirm(manager))throw Error('Original source connect/confirm '+file.file);
   const list=providers(manager,type);
   if(list.isNull()||list.add(16).readU64().toString()!=='1')throw Error('Expected one original provider '+file.file);
   const node=list.add(8).readPointer();
   if(node.equals(list)||!node.readPointer().equals(list)||!node.add(8).readPointer().equals(list))throw Error('Original provider list sentinel');
   const provider=node.add(16).readPointer();
   if(provider.isNull()||!provider.readPointer().equals(m.base.add(file.vptr)))throw Error('Original provider vptr '+file.file);
   for(const imported of file.filterImports){
    const bound=m.base.add(imported.slot).readPointer(),owner=Process.findModuleByAddress(bound);
    const expected=group.files.find(f=>f.file==='libMiPhotoFilter.so');
    if(!owner||owner.path!==expected.path||privateFactoryId(owner)!==expected.buildId)throw Error('Private PhotoFilter binding');
   }
   const createAddress=privateFactoryGuard(m,file.creator);
   if(!provider.readPointer().add(0x20).readPointer().equals(createAddress))throw Error('Original provider creator slot');
   privateFactoryProviders.set(file.alias,{provider,canonical:file.canonical,manager,module:m,create:new NativeFunction(createAddress,'pointer',['pointer'])});
   results.push({alias:file.alias,path:m.path,provider:provider.toString(),vptr:provider.readPointer().toString(),filterImports:file.filterImports.length});
  }
 }
 privateFactoryLoaded=true;
 const result={event:'isolated-original-providers-ready',results,graphChanged:false,ordinaryProviderChanged:false,requiresProviderRestartBeforeUnload:true};send(result);return result;
}
function privateFactoryAddM9(){
 const file=isolatedFactorySpec.m9,m=privateFactoryModule(file.path,file.buildId);
 const {ctor,register,confirm,providers,type,version,lowest}=privateFactoryManagerEntries;
 if(privateFactoryProviders.has(file.alias))throw Error('M9 provider registered once');
 const manager=Memory.alloc(48);manager.writeByteArray(new Uint8Array(48));privateFactoryRetained.push(manager);ctor(manager);
 register(manager,type,version,lowest);
 const connect=new NativeFunction(privateFactoryGuard(m,{va:file.connect,head:file.connectHead}),'bool',['pointer']);
 if(!connect(manager)||!confirm(manager))throw Error('Original M9 private connect');
 const list=providers(manager,type);
 if(list.isNull()||list.add(16).readU64().toString()!=='1')throw Error('One source M9 provider');
 const provider=list.add(8).readPointer().add(16).readPointer();
 if(provider.isNull()||!provider.readPointer().equals(m.base.add(file.vptr)))throw Error('Source M9 provider vptr');
 const address=privateFactoryGuard(m,file.creator);
 if(!provider.readPointer().add(0x20).readPointer().equals(address))throw Error('Source M9 creator slot');
 privateFactoryProviders.set(file.alias,{provider,canonical:file.canonical,manager,module:m,create:new NativeFunction(address,'pointer',['pointer'])});
 const result={event:'isolated-original-m9-provider-ready',path:m.path,provider:provider.toString()};send(result);return result;
}
function privateFactoryString(p){
 const long=(p.readU8()&1)!==0,n=long?Number(p.add(8).readU64()):p.readU8()>>>1;
 if(!Number.isSafeInteger(n)||n<0||n>256)throw Error('Factory string bound');
 return n===0?'':(long?p.add(16).readPointer():p.add(1)).readUtf8String(n);
}
function privateFactoryArm(){
 if(!privateFactoryLoaded||privateFactoryHooks.length)throw Error('Load before arm, once');
 const e=privateFactoryRouteEntries;
 const find=new NativeFunction(e.find,['uint','uint','int','uint','uint64','pointer'],['pointer','pointer']);
 const keys={module:privateFactoryText('xiaomi.app.module'),legend:privateFactoryText('com.xiaomi.sessionparams.legendMode')};
 const original=new NativeFunction(e.factory,'pointer',['pointer','pointer']);
 privateFactoryHooks.push(Interceptor.attach(e.node,{
  onEnter(args){
   this.thread=Process.getCurrentThreadId();let scope=null;
   try{
    const p=args[1],metadata=p.add(0x40).readPointer();
    scope={type:p.readU32(),operation:p.add(4).readU32(),module:null,legend:null};
    if(!metadata.isNull())for(const [name,key] of Object.entries(keys)){
     const x=find(metadata,key),n=Number(x[4].toString());
     scope[name]=n===1?(x[2]===1?x[5].readS32():x[2]===0?x[5].readU8():null):null;
    }
   }catch(error){send({event:'isolated-factory-scope-error',error:String(error)});}
   if(auditScopes++<48)auditLog(4,auditTag,Memory.allocUtf8String(JSON.stringify(scope)));const stack=privateFactoryScopes.get(this.thread)||[];stack.push(scope);privateFactoryScopes.set(this.thread,stack);
  },
  onLeave(){const stack=privateFactoryScopes.get(this.thread);if(stack){stack.pop();if(!stack.length)privateFactoryScopes.delete(this.thread);}}
 }));
 const replacement=new NativeCallback((self,namePointer)=>{
  try{
   const stack=privateFactoryScopes.get(Process.getCurrentThreadId()),scope=stack&&stack[stack.length-1];
   const name=privateFactoryString(namePointer),choice=privateFactoryChoice(scope,name);
   if(choice===null)return original(self,namePointer);
   const source=privateFactoryProviders.get(choice);if(!source)throw Error('Private provider absent '+choice);
   const wrapper=source.create(source.provider);
   if(wrapper.isNull())throw Error('Original creator returned null');
   const owner=Process.findModuleByAddress(wrapper.readPointer());
   if(!owner||!owner.base.equals(source.module.base))throw Error('Original wrapper owner differs');
   send({event:'isolated-original-wrapper',name,choice,scope,path:owner.path,wrapper:wrapper.toString()});return wrapper;
  }catch(error){send({event:'isolated-factory-route-error',error:String(error)});return ptr(0);}
 },'pointer',['pointer','pointer']);
 privateFactoryRetained.push(replacement,original);Interceptor.replace(e.factory,replacement);
 send({event:'isolated-factory-route-ready',ordinaryModesUnchanged:true,metadataWrites:0});
}
rpc.exports={load:privateFactoryLoad,addm9:privateFactoryAddM9,arm:privateFactoryArm,stop(){const jpegr=privateFactoryStopLegendAggregate();const restored=privateFactoryRestoreMileicaProjection();return {loaded:privateFactoryLoaded,providers:privateFactoryProviders.size,residentHandles:privateFactoryHandles.length,jpegrLegendInfoProjection:jpegr,selectorProjection:privateFactoryProjectionSnapshot(),selectorProjectionRestore:restored,requiresProviderRestartBeforeScriptUnload:privateFactoryHandles.length>0||privateFactoryProjectionThunks.length>0||jpegr.hooksAttached>0};}};
send({event:'isolated-factory-trial-ready',loadsNothingUntilRpcLoad:true});

privateFactoryLoad();const sdk=privateFactoryModule('/odm/lib64/libSNPE.so','b7f8cc027e38099c');
(()=>{
const asdExecutionSpec={"path": "/data/vendor/camera/leica-moment-nezha28/official-asd/lib/com.xiaomi.plugin.asd.so", "id": "8085dd2a77246b371f2c457983fb2fcc", "pool": {"buildId": "2ea86aa4aebfdebf2d4aea7169843212", "sha256": "63450b8cf19987b1bce1e247bf489dc3d74fbe3c6fc8e1370cc338344feba376"}, "entries": {"initialize": {"va": 276796, "head": "3f2303d5ff8304d1fd7b0da9fc7300f9"}, "process": {"va": 290636, "head": "3f2303d5e923b96dfd7b01a9fc1300f9"}, "destroy": {"va": 297572, "head": "3f2303d5ffc301d1fd7b01a9fc6f02a9"}, "preexposure": {"va": 308164, "head": "3f2303d5ff8301d1fd7b02a9f71b00f9"}}};
'use strict';
const asdExecutionCounts={initialize:0,process:0,destroy:0,preexposure:0,errors:0};
const asdExecutionHooks=[];
const asdExecutionModule=privateFactoryModule(asdExecutionSpec.path,asdExecutionSpec.id);
privateFactoryModule('/odm/lib64/libmicamGlobalPool.so',asdExecutionSpec.pool.buildId);
// Check actual imports, including private dependencies, before any callbacks.
for(const symbol of ['_ZN15micamGlobalPool10PoolManger11getInstanceEv','_ZN15micamGlobalPool10PoolManger9queryPoolERKNSt3__112basic_stringIcNS1_11char_traitsIcEENS1_9allocatorIcEEEEi']){
 const target=Process.enumerateModules().find(m=>m.path==='/odm/lib64/libmicamGlobalPool.so').getExportByName(symbol);
 const imports=asdExecutionModule.enumerateImports().filter(i=>i.name===symbol);
 if(imports.length!==1||!imports[0].address.equals(target))throw Error('Source ASD shared pool binding');
}
for(const [kind,spec] of Object.entries(asdExecutionSpec.entries)){
 asdExecutionHooks.push(Interceptor.attach(privateFactoryGuard(asdExecutionModule,spec),{
  onEnter(args){
   this.n=++asdExecutionCounts[kind];this.report=this.n<=3||this.n%100===0;
   if(!this.report)return;
   try{
    const row={event:'original-asd-execution',kind,n:this.n,self:args[0].toString()};
    if(kind==='initialize')row.createInfoHex=privateFactoryHex(args[1],0x100);
    if(kind==='preexposure'){
     const p=args[2].readPointer();row.request=args[1].toString();
     row.payloadHex=privateFactoryHex(p,168);row.count=p.readU32();row.enabled=p.add(4).readU8();
    }
    send(row);
   }catch(error){asdExecutionCounts.errors++;send({event:'original-asd-observer-error',kind,error:String(error)});}
  },
  onLeave(ret){if(this.report&&kind==='process')send({event:'original-asd-process-return',n:this.n,status:ret.toInt32()});}
 }));
}
globalThis.originalAsdSnapshot=()=>({...asdExecutionCounts});
send({event:'original-asd-observer-ready',ordinaryGraphChanged:false,sharedPoolCodeIdentical:true});

})();
globalThis.isolatedFactoryRpc=rpc.exports;})();
"use strict";const trialStops=[];const trialLoads=[];let metadataQuery=null;
(()=>{
const logStatic=new NativeFunction(Module.getGlobalExportByName('__android_log_write'),'int',['int','pointer','pointer']);const staticTag=Memory.allocUtf8String('LeicaStatic');const send=x=>logStatic(4,staticTag,Memory.allocUtf8String(JSON.stringify(x)));
'use strict';
const meta=Process.getModuleByName('libcom.xiaomi.metadatautils.so'),adapter=Process.getModuleByName('libmicamera_adapter.so');
const find=new NativeFunction(meta.getExportByName('_ZNK10MiMetadata4findEj'),['uint','uint','int','uint','uint64','pointer'],['pointer','uint']);
const update=new NativeFunction(meta.getExportByName('_ZN10MiMetadata6updateEjPKim'),'int',['pointer','uint','pointer','ulong']);
const resolve=new NativeFunction(meta.getExportByName('_ZN10MiMetadata14getTagFromNameEPKcPj'),'int',['pointer','pointer']);
const name=new NativeFunction(Module.getGlobalExportByName('get_camera_metadata_tag_name'),'pointer',['uint']);
const output=Memory.alloc(4);output.writeU32(0xffffffff);
if(resolve(Memory.allocUtf8String('com.xiaomi.sessionparams.legendMode'),output)!==0)throw new Error('Legend tag absent');
const legend=output.readU32();const keys=[];
for(let t=0xc0000;t<0xc0100;t++){const p=name(t);if(!p.isNull()&&['availableSessionKeys','availableRequestKeys'].includes(p.readCString()))keys.push(t);}
if(keys.length!==2)throw new Error('Cannot resolve platform key list');
const originals=new Map(),retained=[],hooks=[];
const entry=Process.enumerateModules().flatMap(m=>m.enumerateExports()).filter(e=>e.type==='function'&&e.name.includes('getCameraCharacteristicsERNSt3__110shared_ptrI10MiMetadataEE'));
if(entry.length<1)throw new Error('Characteristic export absent');
for(const symbol of entry)hooks.push(Interceptor.attach(symbol.address,{
 onEnter(args){this.out=args[1];},
 onLeave(result){if(result.toInt32()!==0)return;try{
  const object=this.out.readPointer();if(object.isNull())return;
  // Framework owns final JPEG gralloc; advertise RAW10 capacity before it allocates.
  const jpegTag=0x70008,jpeg=find(object,jpegTag);
  if(jpeg[2]===1&&Number(jpeg[4].toString())===1){
   const oldSize=jpeg[5].readS32();
   if(oldSize===19042336||oldSize===19138880){
    const size=Memory.alloc(4);size.writeS32(34840576);retained.push(size);
    const status=update(object,jpegTag,size,1);
    send({event:'legend-jpeg-static-capacity',old:oldSize,next:34840576,status});
   }
  }

  for(const key of keys){
   const item=find(object,key),count=Number(item[4]);if(item[2]!==1||count<1||count>4096)throw new Error('Bad characteristic list');
   const values=[];for(let i=0;i<count;i++)values.push(item[5].add(4*i).readU32());
   if(values.includes(legend))continue;
   const id=object.toString()+':'+key;
   if(!originals.has(id)){const before=Memory.alloc(4*count);before.writeByteArray(item[5].readByteArray(4*count));originals.set(id,{object,key,before,count});}
   const after=Memory.alloc(4*(count+1));for(let i=0;i<count;i++)after.add(4*i).writeU32(values[i]);after.add(4*count).writeU32(legend);retained.push(after);
   const status=update(object,key,after,count+1),check=find(object,key);
   send({event:'legend-characteristic-added',key,oldCount:count,newCount:check[4].toString(),status,legend});
  }
 }catch(e){send({event:'characteristic-error',error:String(e)});}}
}));
send({event:'ready',legend,keys,entries:entry.map(e=>e.name)});
// Saved characteristics are borrowed MiMetadata pointers, without shared_ptr ownership.
// This candidate is only for a runner that restarts the provider after stop.
// Detach hooks; provider restart restores session keys without reading stale objects.
rpc.exports={stop(){for(const h of hooks.splice(0))h.detach();return {restored:[],savedKeyLists:originals.size,characteristicsNativeAccessAtStop:false,restoration:'provider-restart',providerRestartRequired:true};}};

trialStops.push(["legend_session_keys_restart_stop_trial.js",rpc.exports.stop]);})();
(()=>{
'use strict';
// Bounded compatibility trial of Nezha.28's updateLegendCustomFeature.
// Original source: libmicamera_adapter.so 0xb91a0..0xb9494.
const meta=Process.getModuleByName('libcom.xiaomi.metadatautils.so');
const adapter=Process.getModuleByName('libmicamera_adapter.so');
const find=new NativeFunction(meta.getExportByName('_ZNK10MiMetadata4findEPKc'),['uint','uint','int','uint','uint64','pointer'],['pointer','pointer']);
const moduleKey=Memory.allocUtf8String('xiaomi.app.module');
const legendKey=Memory.allocUtf8String('com.xiaomi.sessionparams.legendMode');
const symbol='_ZN7adapter30QcomStreamingFeatureSettingDec26updateCustomFeaturePreProcERN4miFs20MiCustomFeatureParamERNS1_15TuningModeParamE';
let calls=0,changed=0;const seen=new Set();
function selector(moduleId,legend){return moduleId===256?(legend===2?8:7):null;}
if(selector(163,2)!==null||selector(256,2)!==8||selector(256,1)!==7||selector(256,null)!==7)throw new Error('Selector check failed');
const hook=Interceptor.attach(adapter.getExportByName(symbol),{
 onEnter(args){this.param=args[1];this.tuning=args[2];},
 onLeave(){try{
  calls++;
  const metadata=this.param.add(0x10).readPointer();if(metadata.isNull())return;
  const mode=find(metadata,moduleKey),legend=find(metadata,legendKey);
  const moduleId=mode[2]===1&&mode[4].toString()==='1'?mode[5].readS32():null;
  const value=legend[2]===0&&legend[4].toString()==='1'?legend[5].readU8():null;
  const profile=selector(moduleId,value);if(profile===null)return;
  const before=Array.from(new Uint8Array(this.tuning.readByteArray(8)));
  this.tuning.writeU8(this.tuning.readU8()|4);
  this.tuning.add(2).writeU8(profile);
  changed++;
  if(!seen.has(profile)){seen.add(profile);send({event:'original-legend-tuning',moduleId,legend:value,profile,before,after:Array.from(new Uint8Array(this.tuning.readByteArray(8)))});}
 }catch(e){send({event:'tuning-error',error:String(e)});}}
});
send({event:'ready',pid:Process.id});
rpc.exports={stop(){hook.detach();return {calls,changed};}};

trialStops.push(["legend_tuning_trial.js",rpc.exports.stop]);})();
(()=>{
'use strict';
// v77 candidate: exact registry lens routing; tele uses source binning indices only in a private query copy.
// All managers/listeners survive until the owned provider restart; no destructor on stop.
const core=Process.getModuleByName('camera.qcom.core.so'),iq=Process.getModuleByName('libhwliqinterface2.so');
if(core.path!=='/odm/lib64/hw/camera.qcom.core.so'||lensContractBuildId(core)!=='77dc5f7f3a0798b5705cdd2e57092d86')throw new Error('Exact qcom core identity before ABI guard');
const address=iq.base.add(0x204240);
if(address.readU32()!==0xd503233f||address.add(0x28).readU32()!==0xaa0403fc||address.add(0x30).readU32()!==0x2a0303f5||address.add(0x34).readU32()!==0xaa0203f6||core.base.add(0x15f13d4).readU32()!==0xf900801f)throw new Error('Native ABI guard');
const lensContractSpec={
 core:{path:'/odm/lib64/hw/camera.qcom.core.so',buildId:'77dc5f7f3a0798b5705cdd2e57092d86',vtable:0x160e230,ctor:0xaf0330,ctorVtableHead:'e85800d008c10891'},
 iq:{path:'/odm/lib64/libhwliqinterface2.so',buildId:'dcf56c7f62c0709a9900d97acacd0199',vtable:0xfe4ab8,ctor:0x293790,ctorVtableHead:'886a00b008e12a91'},
 maxSelections:64
};
// Reuse v68's bounded readable-range and loaded GNU Build ID checks.
function lensContractCheck(p,n,alignment=1){
 if(!Number.isSafeInteger(n)||n<0||n>4096)throw new Error('Read size bound');
 const a=p.and(ptr('0x00ffffffffffffff'));if(a.isNull()||!a.and(ptr(alignment-1)).isNull())throw new Error('Null/misaligned read');
 let cursor=a,end=a.add(n);for(let i=0;i<8;i++){
  const r=Process.findRangeByAddress(cursor);if(!r||!r.protection.includes('r')||cursor.compare(r.base)<0)throw new Error('Unreadable range');
  const limit=r.base.add(r.size);if(cursor.compare(limit)>=0)throw new Error('Empty range');if(end.compare(limit)<=0)return p;cursor=limit;
 }throw new Error('Read span bound');
}
function lensContractString(p,n){const b=new Uint8Array(lensContractCheck(p,n).readByteArray(n)),end=b.indexOf(0);if(end<0)throw new Error('String bound');return String.fromCharCode(...b.subarray(0,end));}
function lensContractHex(p,n){return Array.from(new Uint8Array(lensContractCheck(p,n).readByteArray(n)),x=>x.toString(16).padStart(2,'0')).join('');}
function lensContractBuildId(m){
 const b=lensContractCheck(m.base,64,8);if(b.readU32()!==0x464c457f||b.add(4).readU8()!==2||b.add(5).readU8()!==1)throw new Error('ELF64LE');
 const off=Number(b.add(32).readU64()),sz=b.add(54).readU16(),count=b.add(56).readU16();
 if(!Number.isSafeInteger(off)||off<0||off>4096||sz!==56||count>32)throw new Error('ELF header bounds');
 for(let i=0;i<count;i++){
  const ph=lensContractCheck(b.add(off+i*sz),56,8);if(ph.readU32()!==4)continue;
  const va=Number(ph.add(16).readU64()),n=Number(ph.add(40).readU64());if(!Number.isSafeInteger(va)||va<0||va>m.size||!Number.isSafeInteger(n)||n<0||n>4096)throw new Error('ELF note bounds');
  const notes=lensContractCheck(b.add(va),n,4);for(let j=0;j+12<=n;){const p=notes.add(j),a=p.readU32(),d=p.add(4).readU32(),t=p.add(8).readU32(),next=12+((a+3)&~3)+((d+3)&~3);
   if(next<12||next>n-j)throw new Error('ELF note size');if(t===3&&a===4&&p.add(12).readU32()===0x00554e47&&d>=8&&d<=32)return lensContractHex(p.add(16),d);j+=next;}
 }throw new Error('Build ID absent');
}
for(const [key,m] of [['core',core],['iq',iq]]){
 const spec=lensContractSpec[key];if(m.path!==spec.path||lensContractBuildId(m)!==spec.buildId||lensContractHex(m.base.add(spec.ctor+0x28),8)!==spec.ctorVtableHead)throw new Error('CV exact loaded identity '+key);
}
const lensContractRows=[],lensContractSeen=new Set();let lensContractErrors=0,stopped=false;
function lensContractRead(module,selection,role){
 const key=JSON.stringify([role,selection.modes,selection.targetTree,module.toString()]);
 if(lensContractSeen.has(key)||lensContractSeen.size>=lensContractSpec.maxSelections)return;
 lensContractSeen.add(key);
 const row={role,...selection,module:module.toString(),moduleRead:false,argumentsChanged:role.endsWith('-source'),wallMs:Date.now(),metadataAncestryRead:false,physicalLensIdentityProven:false};
 try{
  const p=lensContractCheck(module,0x70,8),vtable=p.readPointer();
  row.vtable=vtable.toString();row.typeOwner=Object.entries(lensContractSpec).find(([k,s])=>k!=='maxSelections'&&vtable.equals((k==='core'?core:iq).base.add(s.vtable)))?.[0]||null;
  if(!row.typeOwner)throw new Error('CV vtable type mismatch');
  row.moduleName=lensContractString(p.add(8).readPointer(),13);
  if(row.moduleName!=='cv122_ipe_v2')throw new Error('CV module name mismatch');
  row.schema=[p.add(0x20).readU16(),p.add(0x22).readU16(),p.add(0x24).readU32()];
  if(JSON.stringify(row.schema)!=='[1,2,2]')throw new Error('CV schema mismatch');
  row.moduleId=p.add(0x68).readU32();row.moduleRead=true;
  row.queryModesUnmodified=role!=='tele-source';row.originalTargetModeBytesUnmodified=true;
 }catch(e){lensContractErrors++;row.error=String(e);}
 lensContractRows.push(row);send({event:'lens-contract-cv-selection',...row});
}
const allowed=new Set(['cv122_ipe_v2','cc15_ipe_v2','gamma152_ipe_v2','tdl13_ipe_v2','ltm21_ipe_v2','ltm21_ofe_v2','tmc202_sw_v2','gtm133_ofe_v2','gamma152_ofe_v2']);
function profileOf(modes){const feature=modes.find(([kind])=>kind===3);return feature&&(feature[1]===7||feature[1]===8)?feature[1]:null;}
if(profileOf([[3,8]])!==8||profileOf([[3,7]])!==7||profileOf([[3,0]])!==null||profileOf([])!==null||allowed.has('lsc51_ofe_v2'))throw new Error('Routing self-check');
const prefix='_ZN4CamX17TuningDataManager';
function fn(suffix,ret,types){return new NativeFunction(core.getExportByName(prefix+suffix),ret,types);}
const ctor=fn('C2Ev','void',['pointer']),init=fn('10InitializeEPNS_27TuningDataManagerCreateInfoE','int',['pointer','pointer']);
const load=fn('17LoadTunedDataFileEPKc','int',['pointer','pointer']),parse=fn('19CreateTunedModeTreeEv','int',['pointer']);
const treeOf=fn('12GetChromatixEv','pointer',['pointer']);
const calloc=new NativeFunction(Module.getGlobalExportByName('calloc'),'pointer',['ulong','ulong']);
// Reuse the original manager construction for both unmodified source tuning files.
const sourceManagers=[];
function sourceTuningManager(lens,path){
 const object=calloc(1,0x110);if(object.isNull())throw new Error('Allocation failed');
 const held={lens,object,buffers:[],stage:'allocated'};sourceManagers.push(held);
 try{
  const info=Memory.alloc(4),filename=Memory.allocUtf8String(path);held.buffers.push(info,filename);info.writeU32(0);ctor(object);held.stage='constructed';
  if(init(object,info)!==0||load(object,filename)!==0||parse(object)!==0)throw new Error('Source parse failed');
  const tree=treeOf(object);if(tree.isNull()||lensContractCheck(tree.add(0x18),1).readU8()!==1)throw new Error('Invalid source tree');
  held.tree=tree;held.stage='parsed-retained';return tree;
 }catch(e){held.error=String(e);throw new Error('Source manager retained; restart provider: '+e);}
}
const sourceSpecs=[
 {lens:'wide',path:'/data/vendor/camera/leica-moment-nezha28/nezha28-tuned-wide.bin',bytes:93853592,sha256:'31072ab8433ab2a50d9dc92f996f3c9136a9068e3af307efd3baa186ce6eb8e2',targetFiles:["/odm/lib64/camera/com.qti.tuned.myron_aac_ovx9500_wide_ii.bin", "/odm/lib64/camera/com.qti.tuned.myron_sunny_ovx9500_wide_i.bin"]},
 {lens:'ultra',path:'/data/vendor/camera/leica-moment-nezha28/nezha28-tuned-ultra.bin',bytes:19971340,sha256:'0a03025d626eea643c387197c0830bf19b1303f5b68c27a45bb5ef7db2cd4480',targetFiles:["/odm/lib64/camera/com.qti.tuned.myron_aac_ov50m_ultra_i.bin"]},
 {lens:'tele',path:'/data/vendor/camera/leica-moment-nezha28/nezha28-tuned-tele.bin',bytes:50122339,sha256:'09a2faccacb1518d8880a93061a968674583b1b4460fd2da6ad8f3c49c1fa9b3',targetFiles:["/odm/lib64/camera/com.qti.tuned.myron_aac_s5kjn5_tele_ii.bin", "/odm/lib64/camera/com.qti.tuned.myron_semco_s5kjn5_tele_i.bin"]}
];
const sourceTrees=Object.fromEntries(sourceSpecs.map(s=>[s.lens,sourceTuningManager(s.lens,s.path)]));
let changed=0,errors=0,skippedTree=0,targetTree=null,registryReads=0;const seen=new Set();
const changedByLens={wide:0,ultra:0,tele:0},routeAttempts=new Set(),routeBindings=new Map(),skippedSelections=new Set();
function lensRouteFromSnapshot(target,snapshot){
 if(!snapshot||snapshot.stableRegistry!==true||snapshot.readOnly!==true||snapshot.nativeCalls!==false||!Array.isArray(snapshot.rows)||snapshot.rows.length<1||snapshot.rows.length>32)return null;
 const matches=snapshot.rows.filter(r=>r.tree===target);
 if(matches.length!==1)return null;const row=matches[0];
 if(row.error||row.nullTree!==false||row.absolutePath!==true||row.stablePointers!==true)return null;
 const source=sourceSpecs.find(s=>s.targetFiles.includes(row.storedModuleName));
 if(!source||snapshot.rows.filter(r=>r.storedModuleName===row.storedModuleName).length!==1)return null;
 return {lens:source.lens,targetFile:row.storedModuleName,registryManager:row.manager,registryIndex:row.index};
}
function sourceRouteFor(target){
 const key=target.toString();if(routeBindings.has(key))return routeBindings.get(key);
 if(routeAttempts.has(key)||routeAttempts.size>=16)return null;
 const registry=globalThis.nezha28SensorTuningRegistry;if(!registry||typeof registry.snapshot!=='function')return null;
 routeAttempts.add(key);registryReads++;
 const route=lensRouteFromSnapshot(key,registry.snapshot());if(!route)return null;
 const binding={...route,targetTree:key,sourceTree:sourceTrees[route.lens],boundWallMs:Date.now()};routeBindings.set(key,binding);
 if(binding.lens==='wide')targetTree=target;
 send({event:'color-routing-registry-bound',...route,targetTree:key,sourceTree:binding.sourceTree.toString(),boundWallMs:binding.boundWallMs,modeBytesChanged:false,fileHashesRequireHostVerification:true});
 return binding;
}
// Original configs identify equivalent 4:3/16:9 binning modes: target 1/8, source 4/15.
// No sensor metadata or calibration is changed. The synchronous getter borrows a private copy.
function sourceQueryModes(lens,modes){
 if(lens!=='tele')return modes;
 if(modes.length!==8||modes.some(([kind],i)=>kind!==i))return null;
 if(modes[0][1]!==0||modes[2][1]!==0||![7,8].includes(modes[3][1])||(![0,7].includes(modes[4][1])&&!(modes[3][1]===8&&modes[4][1]===22))||modes.slice(5).some(([,value])=>value!==0))return null;
 const sensor={1:4}[modes[1][1]];if(sensor===undefined)return null;
 return modes.map(([kind,value])=>[kind,kind===1?sensor:value]);
}
const nativeRouteOwners=[],nativeRouteRecords=new Map(),nativeNames=Array.from(allowed);
const nativeState=Memory.alloc(32768);nativeState.writeByteArray(new Uint8Array(32768));
const nativeResolve=new NativeCallback(target=>{
 try{
  const key=target.toString();if(nativeRouteRecords.has(key))return nativeRouteRecords.get(key);
  const binding=sourceRouteFor(target);
  // Registry can appear after the first query: preserve the original retry rule.
  if(!binding&&!routeAttempts.has(key))return ptr(0);
  const p=Memory.alloc(16);p.writePointer(binding?binding.sourceTree:ptr(0));p.add(8).writeU32(binding?['wide','ultra','tele'].indexOf(binding.lens)+1:0);
  nativeRouteOwners.push(p);nativeRouteRecords.set(key,p);return p;
 }catch(e){errors++;send({event:'color-routing-error',error:String(e)});return ptr(0);}
},'pointer',['pointer']);
let nativeModesOffset=0;
const nativeObserve=new NativeCallback((q,result)=>{
 try{
  const count=q.add(16).readU32(),name=nativeNames[q.add(20).readU32()],target=q.readPointer(),r=q.add(8).readPointer();
  const lens=['wide','ultra','tele'][r.add(8).readU32()-1],binding=routeBindings.get(target.toString());
  const modes=Array.from({length:count},(_,i)=>[q.add(nativeModesOffset+8*i).readU32(),q.add(nativeModesOffset+8*i+4).readU32()]);
  const selection={name,profile:profileOf(modes),modes,sourceQueryModes:sourceQueryModes(lens,modes),targetTree:target.toString(),sourceLens:lens,targetStoredFile:binding.targetFile};
  new NativeFunction(Module.getGlobalExportByName('__android_log_write'),'int',['int','pointer','pointer'])(4,Memory.allocUtf8String('LeicaToneRoute'),Memory.allocUtf8String(JSON.stringify({event:result.isNull()?'color-routing-null':q.add(24).readU32()===2?'m9-target-ltm-tmc-selected':'original-color-selected',...selection,sourceTree:(q.add(24).readU32()===2?target:r.readPointer()).toString(),module:result.toString()})));
  if(name==='cv122_ipe_v2'&&!result.isNull())lensContractRead(result,selection,lens+'-source');
 }catch(e){errors++;send({event:'color-routing-error',error:String(e)});}
},'void',['pointer','pointer']);
const nativeColor=new CModule("#include <string.h>\n#include <stdint.h>\n\ntypedef struct { uint32_t kind, value; } Mode;\n/* Same acceptance rules as sourceQueryModes; writes only the invocation's copy. */\nint route_modes(unsigned lens, const Mode *m, unsigned n, Mode *copy) {\n  unsigned i, profile = 0, sensors = 0, sensor = 0;\n  if (!m || n < 1 || n > 16 || ((uintptr_t)m & 3)) return 0;\n  for (i = 0; i < n; i++) {\n    if (m[i].kind == 3 && !profile) { profile = m[i].value; break; }\n  }\n  if (profile != 7 && profile != 8) return 0;\n  if (lens == 2) {\n    for (i = 0; i < n; i++) if (m[i].kind == 1) { sensors++; sensor = m[i].value; }\n    return sensors == 1 && sensor == 1;\n  }\n  if (lens != 3) return lens == 1;\n  if (n != 8) return 0;\n  for (i = 0; i < n; i++) if (m[i].kind != i) return 0;\n  if (m[0].value || m[2].value || (m[4].value != 0 && m[4].value != 7 && !(profile == 8 && m[4].value == 22))) return 0;\n  for (i = 5; i < n; i++) if (m[i].value) return 0;\n  if (m[1].value != 1) return 0;\n  memcpy(copy, m, n * sizeof(Mode));\n  copy[1].value = m[1].value == 1 ? 4 : 15;\n  return 1;\n}\n\nint keep_m9_ltm(unsigned profile,unsigned lens,unsigned name) { (void)profile; (void)lens; (void)name; return 0; }\n\n#ifndef CHECK\n#include <gum/guminterceptor.h>\n#include <glib.h>\ntypedef struct { void *source; unsigned lens; } Route;\ntypedef struct { void *target; Route *route; } Binding;\ntypedef struct {\n  void *target; Route *route; unsigned count, name, selected, sample;\n  Mode original[16], copy[8];\n} Query;\ntypedef struct {\n  GMutex mutex; unsigned binding_count, seen_count;\n  Binding bindings[16]; Query seen[64];\n  volatile gint calls, changed[3], skipped, nulls;\n} State;\nextern State state;\nextern Route *resolve(void *target);\nextern void observe(Query *query, void *result);\nstatic int equal_modes(const Mode *a, const Mode *b, unsigned n) { unsigned i; for (i = 0; i < n; i++) if (a[i].kind != b[i].kind || a[i].value != b[i].value) return 0; return 1; }\nstatic const char *names[] = {\"cv122_ipe_v2\", \"cc15_ipe_v2\", \"gamma152_ipe_v2\", \"tdl13_ipe_v2\", \"ltm21_ipe_v2\", \"ltm21_ofe_v2\", \"tmc202_sw_v2\", \"gtm133_ofe_v2\", \"gamma152_ofe_v2\"};\nvoid init(void) { g_mutex_init(&state.mutex); }\nstatic void increment(volatile gint *counter) { g_mutex_lock(&state.mutex); (*counter)++; g_mutex_unlock(&state.mutex); }\nvoid on_enter(GumInvocationContext *ic) {\n  Query *q = gum_invocation_context_get_listener_invocation_data(ic, sizeof(Query));\n  const char *name = gum_invocation_context_get_nth_argument(ic, 1);\n  Mode *m = gum_invocation_context_get_nth_argument(ic, 2);\n  unsigned n = (uintptr_t)gum_invocation_context_get_nth_argument(ic, 3), i, profile = 0;\n  Route *route = NULL;\n  if (!q) return;\n  q->selected = q->sample = 0;\n  increment(&state.calls);\n  if (!m || n < 1 || n > 16 || ((uintptr_t)m & 3)) return;\n  for (i = 0; i < n; i++) if (m[i].kind == 3) { profile = m[i].value; break; }\n  if (profile != 7 && profile != 8) return;\n  for (i = 0; i < 9; i++) if (name && strcmp(name, names[i]) == 0) break;\n  if (i == 9) return;\n  q->name = i; q->count = n;\n  q->target = gum_invocation_context_get_nth_argument(ic, 0);\n  g_mutex_lock(&state.mutex);\n  for (i = 0; i < state.binding_count; i++) if (state.bindings[i].target == q->target) { route = state.bindings[i].route; break; }\n  g_mutex_unlock(&state.mutex);\n  if (!route) {\n    route = resolve(q->target);\n    if (!route) return;\n    g_mutex_lock(&state.mutex);\n    for (i = 0; i < state.binding_count; i++) if (state.bindings[i].target == q->target) break;\n    if (i == state.binding_count && i < 16) { state.bindings[i].target = q->target; state.bindings[i].route = route; state.binding_count++; }\n    g_mutex_unlock(&state.mutex);\n  }\n  if (!route->source || !route_modes(route->lens, m, n, q->copy)) { increment(&state.skipped); return; }\n  q->route = route; q->selected = keep_m9_ltm(profile, route->lens, q->name) ? 2 : 1;\n  memcpy(q->original, m, n * sizeof(Mode));\n  if (q->selected == 1 && route->lens == 3) gum_invocation_context_replace_nth_argument(ic, 2, q->copy);\n  if (q->selected == 1) {\n    gum_invocation_context_replace_nth_argument(ic, 0, route->source);\n    increment(&state.changed[route->lens - 1]);\n  }\n  g_mutex_lock(&state.mutex);\n  for (i = 0; i < state.seen_count; i++) {\n    Query *s = &state.seen[i];\n    if (s->target == q->target && s->name == q->name && s->count == n && equal_modes(s->original, m, n)) break;\n  }\n  if (i == state.seen_count && i < 64) { state.seen[i] = *q; state.seen_count++; q->sample = 1; }\n  g_mutex_unlock(&state.mutex);\n}\nvoid on_leave(GumInvocationContext *ic) {\n  Query *q = gum_invocation_context_get_listener_invocation_data(ic, sizeof(Query));\n  if (!q || !q->selected) return;\n  void *result = gum_invocation_context_get_return_value(ic);\n  if (!result) increment(&state.nulls);\n  if (q->sample) observe(q, result);\n}\nunsigned state_size(void) { return sizeof(State); }\nunsigned query_size(void) { return sizeof(Query); }\nunsigned query_modes_offset(void) { return G_STRUCT_OFFSET(Query, original); }\nunsigned counters(unsigned i) {\n  unsigned result; g_mutex_lock(&state.mutex);\n  if (i == 0) result = state.calls;\n  else if (i < 4) result = state.changed[i - 1];\n  else if (i == 4) result = state.skipped;\n  else result = state.nulls;\n  g_mutex_unlock(&state.mutex); return result;\n}\n#endif\n",{state:nativeState,resolve:nativeResolve,observe:nativeObserve});
const nativeUnsigned=(name,args=[])=>new NativeFunction(nativeColor[name],'uint',args);
if(nativeUnsigned('state_size')()>32768||nativeUnsigned('query_size')()>256)throw new Error('Native color state bounds');
nativeModesOffset=nativeUnsigned('query_modes_offset')();
new NativeFunction(nativeColor.init,'void',[])();
const nativeModes=new NativeFunction(nativeColor.route_modes,'int',['uint','pointer','uint','pointer']);
// One runnable equivalence check against the existing routing function, before attaching.
for(const lens of ['wide','ultra','tele'])for(const profile of [0,7,8,9])for(const sensor of [0,1,4])for(const scene of [0,7,9,22])for(const count of [0,1,8,9,16]){
 const modes=Array.from({length:count},(_,i)=>[i,i===1?sensor:i===3?profile:i===4?scene:0]);
 const p=Memory.alloc(128),out=Memory.alloc(128);p.writeByteArray(new Uint8Array(128));modes.forEach(([k,v],i)=>{p.add(i*8).writeU32(k);p.add(i*8+4).writeU32(v);});
 const expected=profileOf(modes)!==null&&sourceQueryModes(lens,modes)!==null&&(lens!=='ultra'||modes.filter(([k])=>k===1).length===1&&sensor===1);
 const actual=nativeModes(['wide','ultra','tele'].indexOf(lens)+1,p,count,out)!==0;
 if(actual!==expected)throw new Error('Native routing equivalence '+JSON.stringify({lens,modes,actual,expected}));
 if(actual&&lens==='tele'&&out.add(12).readU32()!==sourceQueryModes(lens,modes)[1][1])throw new Error('Native tele copy equivalence');
 if(count&&p.add(12).readU32()!==(count>1?sensor:0))throw new Error('Native input mutation');
}
// Native listener pointers do not own the CModule or callback closures.
// Hold every executable owner through the provider lifetime, including after eternalize.
globalThis.nezha28ColorHotpathOwners={module:nativeColor,resolve:nativeResolve,observe:nativeObserve,state:nativeState,routes:nativeRouteOwners};
// CModule mappings are cloaked from Process.findRangeByAddress. Test lifetime
// after this closure returns, through an actual call following forced GC.
setImmediate(()=>{gc();if(nativeUnsigned('state_size')()>32768)throw new Error('Native color GC lifetime');send({event:'color-routing-gc-lifetime-passed'});});
const hook=Interceptor.attach(address,{onEnter:nativeColor.on_enter,onLeave:nativeColor.on_leave});
send({event:'color-routing-ready',nativeHotpath:true,equivalenceCases:900,allowed:nativeNames,sourceTrees:Object.fromEntries(Object.entries(sourceTrees).map(([k,v])=>[k,v.toString()])),sourceSpecs,registryRequired:true,teleRoutingEnabled:true,targetModeBytesChanged:false,sourceQueryBinningMap:{1:4,8:15}});
const nativeCount=nativeUnsigned('counters',['uint']);
rpc.exports={stop(){return {nativeHotpath:true,calls:nativeCount(0),changedByLens:{wide:nativeCount(1),ultra:nativeCount(2),tele:nativeCount(3)},skipped:nativeCount(4),nulls:nativeCount(5),errors,registryReads,retainedListeners:1,managerRetainedUntilProviderRestart:true,requiresProviderRestartBeforeScriptUnload:true};}};

trialStops.push(["legend_color_tuning_lens_contract_v77_trial.js",rpc.exports.stop]);})();
(()=>{
'use strict';
// Port of Nezha.28 capture updateLegendCustomFeature at 0xa7ee0..0xa8214.
const meta=Process.getModuleByName('libcom.xiaomi.metadatautils.so'),adapter=Process.getModuleByName('libmicamera_adapter.so');
const find=new NativeFunction(meta.getExportByName('_ZNK10MiMetadata4findEPKc'),['uint','uint','int','uint','uint64','pointer'],['pointer','pointer']);
const moduleKey=Memory.allocUtf8String('xiaomi.app.module'),legendKey=Memory.allocUtf8String('com.xiaomi.sessionparams.legendMode');
function bytesFor(before,legend,raw,component){return m10rBokehPolicy.captureBytes(before,legend,raw,component);}
const sample=[0x78,1,0,3,4,5,6,7];
if(JSON.stringify(bytesFor(sample,2,false,''))!==JSON.stringify([0xf4,1,8,3,4,5,6,7])||bytesFor(sample,1,true,'FormatConvertorInstance')[3]!==3||bytesFor(sample,1,false,'FormatConvertorInstance')[3]!==0x24||bytesFor(sample,1,false,'FormatConvertorInstancePreRawEmbeder')[4]!==0xbc||sample[0]!==0x78)throw new Error('Capture selector check');
const hooks=[];let calls=0,changed=0,errors=0;
for(const [stage,offset] of [['PostProc',0x98424]]){
 const symbol='_ZN7adapter28QcomCaptureFeatureSettingDec'+(stage==='PreProc'?'26':'27')+'updateCustomFeature'+stage+'ERN4miFs20MiCustomFeatureParamEbRNS1_15TuningModeParamE';
 const address=adapter.getExportByName(symbol);if(!address.equals(adapter.base.add(offset))||address.readU32()!==0xd503233f)throw new Error('Capture ABI guard');
 hooks.push(Interceptor.attach(address,{
  onEnter(args){this.param=args[1];this.raw=args[2].toInt32()!==0;this.tuning=args[3];},
  onLeave(){try{
   calls++;const metadata=this.param.add(0x10).readPointer();if(metadata.isNull())return;
   const mode=find(metadata,moduleKey),legend=find(metadata,legendKey);
   const moduleId=mode[2]===1&&mode[4].toString()==='1'?mode[5].readS32():null;
   const value=legend[2]===0&&legend[4].toString()==='1'?legend[5].readU8():null;
   const normalized=m10rBokehPolicy.nativeLegend(value);if(moduleId!==256||![1,2].includes(normalized))return;
   let component='';
   if(normalized===1&&!this.raw){const s=this.param.add(0x80),long=(s.readU8()&1)!==0,len=long?Number(s.add(8).readU64()):s.readU8()>>>1;if(len>512)throw new Error('Component string bound');component=(long?s.add(16).readPointer():s.add(1)).readUtf8String(len);}
   const before=Array.from(new Uint8Array(this.tuning.readByteArray(8))),after=bytesFor(before,normalized,this.raw,component);
   this.tuning.writeByteArray(after);changed++;
   if(changed<=32)send({event:'original-legend-capture-tuning',stage,moduleId,legend:value,raw:this.raw,component,before,after});
  }catch(e){errors++;send({event:'capture-tuning-error',error:String(e)});}}
 }));
}
send({event:'capture-tuning-ready'});
rpc.exports={stop(){for(const hook of hooks)hook.detach();return {calls,changed,errors};}};

trialStops.push(["legend_capture_tuning_trial.js",rpc.exports.stop]);})();
(()=>{
'use strict';
// Nezha .28 policy 0x1b6c50 and engine 0x1219f0 rules, applied after target originals.
function legendSuffix(signature,legend){return m10rBokehPolicy.signature(signature,legend);}
function legendGraph(type,operation,flag68,moduleId,legend){return m10rBokehPolicy.graph(type,operation,flag68,moduleId,legend);}

function ruleCheck() {
  m10rBokehPolicy.ruleCheck();
  for(const mode of [0x8001,0x9002]) {
    if(!legendGraph(0,mode,0,256,1).endsWith('/legendsnapshot.json'))throw Error('Session ABI route');
    if(legendGraph(0,mode,0,163,1)!==null || legendGraph(0,mode,0,256,0)!==null)throw Error('Session ABI scope');
  }
  const yes = legendGraph(0, 0x8001, 0, 256, 2);
  if (!yes.endsWith('/legendmonopansnapshot.json') || !legendGraph(0, 0x8001, 2, 256, 1).endsWith('/legendsnapshot.json')) throw new Error('Original graph rule');
  for (const args of [[1,0x8001,0,256,2],[0,0x8000,0,256,2],[0,0x8001,1,256,2],[0,0x8001,0,163,2],[0,0x8001,0,256,0]]) if (legendGraph(...args) !== null) throw new Error('Graph exclusion');
  if (legendSuffix('SAT_LEGEND',2) !== 'SAT_LEGENDMONOPAN' || legendSuffix('SAT_LEGENDMONOPAN',1) !== 'SAT_LEGEND' || legendSuffix('SAT_LEGEND',1) !== 'SAT_LEGEND' || legendSuffix('',2) !== null || legendSuffix('X',0) !== null) throw new Error('Signature rule');
  return {passed: true, graphCases: 7, signatureCases: 5};
}
ruleCheck();
if (typeof Process === 'undefined') {
  console.log(JSON.stringify(ruleCheck()));
} else {
  const hooks = [];
  let attempted = false, ready = false, stopped = false, errors = 0, signatures = 0, selections = 0, darkrooms = 0, disabled = false;
  function hex(p,n) { return Array.from(new Uint8Array(p.readByteArray(n)), b => b.toString(16).padStart(2,'0')).join(''); }
  function buildId(module) {
    const b=module.base;
    if (b.readU32()!==0x464c457f || b.add(4).readU8()!==2 || b.add(5).readU8()!==1) throw new Error('ELF64 LE identity');
    const offset=Number(b.add(32).readU64()),size=b.add(54).readU16(),count=b.add(56).readU16();
    if (offset>4096 || size!==56 || count>32) throw new Error('Program headers bound');
    for(let i=0;i<count;i++) {
      const ph=b.add(offset+i*size); if(ph.readU32()!==4)continue;
      const va=Number(ph.add(16).readU64()),length=Number(ph.add(40).readU64());
      if(length>4096)throw new Error('Note bound');
      for(let j=0;j+12<=length;) {
        const p=b.add(va+j),name=p.readU32(),desc=p.add(4).readU32(),type=p.add(8).readU32(),next=12+((name+3)&~3)+((desc+3)&~3);
        if(next<12||next>length-j)throw new Error('Malformed note');
        if(type===3 && name===4 && p.add(12).readU32()===0x00554e47 && desc>=16 && desc<=32)return hex(p.add(16),desc);
        j+=next;
      }
    }
    throw new Error('Build ID absent');
  }
  function guard(module,id,symbol,offset,bytes) {
    if(buildId(module)!==id)throw new Error('Wrong library identity '+module.name);
    // VA was verified against this exact ELF's dynsym. Avoid dlsym/export
    // enumeration here: those may enter the linker while a camera DLL loads.
    const p=module.base.add(offset);
    if(hex(p,16)!==bytes)throw new Error('Wrong entry '+symbol);
    return p;
  }
  function text(p,count) {
    if(!Number.isInteger(count)||count<0||count>1024||(count>0&&p.isNull()))throw new Error('UTF8 bound');
    if(count===0)return '';
    const bytes=new Uint8Array(p.readByteArray(count)),nul=bytes.indexOf(0),n=nul<0?count:nul;
    return n===0?'':p.readUtf8String(n);
  }
  function string(p) {
    if(p.isNull())throw new Error('Null std::string');
    const long=(p.readU8()&1)!==0,n=long?Number(p.add(8).readU64()):p.readU8()>>>1;
    return text(long?p.add(16).readPointer():p.add(1),n);
  }
  function arm() {
    send({event:'legend-snapshot-arm-stage',stage:'begin'});
    const meta=Process.getModuleByName('libcom.xiaomi.metadatautils.so'),policy=Process.getModuleByName('libmicamera_hal_policy.so'),engine=Process.getModuleByName('libmialgoengine.so');
    const findAddress=guard(meta,'3c38d5e1c4299ddc32bd8cd950c967ff','_ZNK10MiMetadata4findEPKc',0xdf30,'3f2303d5ff0301d1fd7b01a9f51300f9');
    // Target 0xeed0: x0=this, x1=name, x2=C string; 0xef48 strlen+1,
    // 0xef50..60 update(this,tag,value,type0,count), 0xef64 returns int zero.
    const updateAddress=guard(meta,'3c38d5e1c4299ddc32bd8cd950c967ff','_ZN10MiMetadata6updateEPKcS1_',0xeed0,'3f2303d5ff0301d1fd7b01a9f65702a9');
    const darkroom=guard(policy,'3a009a7d04b3cdd897c8433cb4cb6da4','_ZN6policy23DeviceSessionPolicyImpl27buildDarkroomConfigOverrideEibNSt3__110shared_ptrI10MiMetadataEE',0x1d6f70,'3f2303d5ea0f18fce923016dfd7b02a9');
    const select=guard(engine,'175e331d07f597f7defe6f351e59dc49','_ZN7mialgo217MiaOfflineSession14selectPipelineEPNS_15MiaCreateParamsERNSt3__112basic_stringIcNS3_11char_traitsIcEENS3_9allocatorIcEEEE',0x187000,'3f2303d5ff0305d1fd7b0ea9fc6f0fa9');
    send({event:'legend-snapshot-arm-stage',stage:'entry-guards-passed'});
    const find=new NativeFunction(findAddress,['uint','uint','int','uint','uint64','pointer'],['pointer','pointer']);
    const update=new NativeFunction(updateAddress,'int',['pointer','pointer','pointer']);
    const prefix='_ZNSt3__112basic_stringIcNS_11char_traitsIcEENS_9allocatorIcEEE';
    // Both /system and /vendor libc++.so are loaded. The engine does not import
    // assign in this build; its actual string destructor import identifies the
    // allocator/ABI owner. Never choose a same-basename module globally.
    // Exact target R_AARCH64_GLOB_DAT for basic_string<char>::D2Ev is
    // VA 0x1d7a50; DT_FLAGS BIND_NOW and DT_FLAGS_1 NOW. Read its resolved
    // pointer directly, without enumerateImports (which may resolve symbols).
    const anchorSlot=engine.base.add(0x1d7a50),anchorAddress=anchorSlot.readPointer();
    if(anchorAddress.isNull())throw new Error('Engine string import is unresolved');
    const cxx=Process.findModuleByAddress(anchorAddress);
    if(!cxx||cxx.name!=='libc++.so')throw new Error('Engine string import owner mismatch');
    const cxxId=buildId(cxx),variants={
      ada37e5198285720b02f7d77fd27626c7782fe29:{assign:0x97f34,assignBytes:'5f2403d50dddff173f2303d5fd7bbba9',destroy:0x97820},
      '3c55e736843ec0ef5373038263fc7da706a01eba':{assign:0xa61e4,assignBytes:'5f2403d57bddff173f2303d5fd7bbaa9',destroy:0xa5ff0}
    },variant=variants[cxxId];
    if(!variant)throw new Error('Wrong engine libc++ identity '+cxx.path+' '+cxxId);
    if(!anchorAddress.equals(cxx.base.add(variant.destroy)))throw new Error('Bound engine destructor differs from verified libc++ D2/D1 alias');
    send({event:'legend-snapshot-arm-stage',stage:'bound-libcxx',path:cxx.path,buildId:cxxId,address:anchorAddress.toString()});
    const assign=new NativeFunction(guard(cxx,cxxId,prefix+'6assignEPKcm',variant.assign,variant.assignBytes),'pointer',['pointer','pointer','ulong']);
    const destroy=new NativeFunction(guard(cxx,cxxId,prefix+'D1Ev',variant.destroy,'5f2403d50800403948000037c0035fd6'),'void',['pointer']);
    // Use libc++'s allocator-aware assign; never transplant a JS allocation into owned string storage.
    send({event:'legend-snapshot-arm-stage',stage:'native-string-check-start'});
    const test=Memory.alloc(24);test.writeByteArray(new Uint8Array(24));
    try{for(const s of ['A','/odm/etc/camera/xiaomi/legendmonopansnapshot.json','B']){assign(test,Memory.allocUtf8String(s),s.length);if(string(test)!==s)throw new Error('Native string ABI check');}}finally{destroy(test);}
    send({event:'legend-snapshot-arm-stage',stage:'native-string-check-passed'});
    const check=Memory.alloc(3);check.writeByteArray([65,0,255]);if(text(check,3)!=='A'||text(check,0)!=='')throw new Error('NUL check');
    const keys=Object.fromEntries([['module','xiaomi.app.module'],['legend','com.xiaomi.sessionparams.legendMode'],['signature','com.xiaomi.mivi2.postSessionSig']].map(([n,s])=>[n,Memory.allocUtf8String(s)]));
    function metadata(p) {
      if(p.isNull())return null;const out={};
      for(const [name,key] of Object.entries(keys)){
        const x=find(p,key),n=Number(x[4].toString());
        out[name]=n===0?null:name==='signature'?(x[2]===0?text(x[5],n):null):n===1?(x[2]===1?x[5].readS32():x[2]===0?x[5].readU8():null):null;
      }
      return out;
    }
    function fault(stage,e) { errors++;disabled=true;send({event:'legend-snapshot-error',stage,error:String(e),mutationsDisabled:true}); }
    hooks.push(Interceptor.attach(darkroom,{
      onEnter(args){try{this.output=this.context.x8;this.operation=args[0].add(0xfc).readU32();this.sessionPointer=args[0].add(0x30).readPointer();this.session=metadata(this.sessionPointer);}catch(e){fault('darkroom-enter',e);}},
      onLeave(){if(!this.output)return;try{
        darkrooms++;const config=this.output.readPointer();if(config.isNull())return;
        const p=config.add(0x28).readPointer(),before=metadata(p);let after=before,status=null;
        if(!disabled && [0x8001,0x9002].includes(this.operation) && this.session && this.session.module===256 && [1,2].includes(this.session.legend)){
          if(p.equals(this.sessionPointer))throw new Error('Config metadata is not private');
          if(!before||before.module!==256||before.legend!==this.session.legend)throw new Error('Config/session identity differs');
          const s=legendSuffix(before.signature,this.session.legend);
          if(s!==null&&s!==before.signature){status=update(p,keys.signature,Memory.allocUtf8String(s));after=metadata(p);if(status!==0||after.signature!==s)throw new Error('Signature write/readback');signatures++;}
        }
        send({event:'legend-darkroom-config',operation:this.operation,session:this.session,config:config.toString(),before,after,status});
      }catch(e){fault('darkroom-leave',e);}}
    }));
    hooks.push(Interceptor.attach(select,{
      onEnter(args){try{this.output=this.context.x8;this.type=args[1].readU32();this.operation=args[1].add(4).readU32();this.flag68=args[1].add(0x68).readU8();this.metadata=metadata(args[1].add(0x40).readPointer());this.argument=string(args[2]);}catch(e){fault('select-enter',e);}},
      onLeave(){if(!this.output)return;try{
        const before=string(this.output),m=this.metadata,after=!disabled&&m?legendGraph(this.type,this.operation,this.flag68,m.module,m.legend):null;
        if(after!==null&&after!==before){assign(this.output,Memory.allocUtf8String(after),after.length);if(string(this.output)!==after)throw new Error('Graph write/readback');selections++;}
        send({event:'legend-snapshot-graph',type:this.type,operation:this.operation,flag68:this.flag68,metadata:m,argument:this.argument,before,after:after===null?before:after,changed:after!==null&&after!==before});
      }catch(e){fault('select-leave',e);}}
    }));
    ready=true;send({event:'legend-snapshot-ready',ruleCheck:ruleCheck(),originalsPreserved:true,libcxx:{path:cxx.path,buildId:cxxId,engineImport:prefix+'D2Ev',address:anchorAddress.toString(),boundSlot:anchorSlot.toString()}});
  }
  // ModuleObserver runs on the loader's stack. Resolve exports, attach hooks and
  // exercise native libc++ only after returning from that synchronous callback.
  const watcher=Process.attachModuleObserver({onAdded(){setImmediate(()=>{
    if(stopped||attempted||!['libcom.xiaomi.metadatautils.so','libmicamera_hal_policy.so','libmialgoengine.so','libc++.so'].every(n=>Process.findModuleByName(n)))return;
    attempted=true;try{arm();}catch(e){disabled=true;for(const h of hooks)h.detach();hooks.length=0;send({event:'legend-snapshot-install-error',error:String(e)});}
  });}});
  rpc.exports={stop(){stopped=true;watcher.detach();for(const h of hooks)h.detach();hooks.length=0;return {ready,attempted,darkrooms,signatures,selections,errors,disabled,providerRestartRequired:signatures>0||selections>0};}};
}

trialStops.push(["legend_snapshot_trial.js",rpc.exports.stop]);})();
(()=>{
'use strict';
// Read-only node/provider and original algorithm execution evidence. No plugin is loaded by this script.
function executionEvidence(counts) {
  return {m3V1: (counts['filmnoise-v1:0']||0)>0 && (counts['MonopanProcess:0']||0)>0,
};
}
if (executionEvidence({'filmnoise-v2:0':1}).m3V1 || !executionEvidence({'filmnoise-v1:0':1,'MonopanProcess:0':1}).m3V1) throw new Error('Execution evidence check');
if (typeof Process === 'undefined') {
  console.log(JSON.stringify({passed:true,evidenceCases:2}));
} else {
  const hooks=[],installed=new Set(),counts={};let errors=0,stopped=false;
  function hex(p,n){return Array.from(new Uint8Array(p.readByteArray(n)),b=>b.toString(16).padStart(2,'0')).join('');}
  function buildId(m){
    const b=m.base;if(b.readU32()!==0x464c457f||b.add(4).readU8()!==2||b.add(5).readU8()!==1)throw new Error('ELF identity');
    const off=Number(b.add(32).readU64()),size=b.add(54).readU16(),count=b.add(56).readU16();if(off>4096||size!==56||count>32)throw new Error('ELF headers bound');
    for(let i=0;i<count;i++){
      const ph=b.add(off+i*size);if(ph.readU32()!==4)continue;
      const va=Number(ph.add(16).readU64()),n=Number(ph.add(40).readU64());if(n>4096)throw new Error('ELF notes bound');
      for(let j=0;j+12<=n;){const p=b.add(va+j),a=p.readU32(),d=p.add(4).readU32(),t=p.add(8).readU32(),next=12+((a+3)&~3)+((d+3)&~3);if(next<12||next>n-j)throw new Error('ELF note size');if(t===3&&a===4&&p.add(12).readU32()===0x00554e47&&d>=16&&d<=32)return hex(p.add(16),d);j+=next;}
    }
    throw new Error('Build ID absent');
  }
  function error(stage,e){errors++;send({event:'legend-execution-error',stage,error:String(e)});}
  const specs={
    'com.xiaomi.plugin.filmnoise.so':{id:'5c5b9f75f7d8c7de4fc0b06100e36211',entries:[
      ['filmnoise-init','_ZN15FilmNoisePlugin10initializeEP10CreateInfo16MiaNodeInterface',0x4368,'3f2303d5fd7bbea9f44f01a9fd030091'],
      ['filmnoise-v1','_ZN15FilmNoisePlugin14processRequestEP18ProcessRequestInfo',0x46b0,'3f2303d5fd7bbaa9fc6f01a9fa6702a9'],
      ['filmnoise-v2','_ZN15FilmNoisePlugin14processRequestEP20ProcessRequestInfoV2',0x6490,'5f2403d5e0031f2ac0035fd65f2403d5']]},
    'libmialgo_monopan.so':{id:'b283b213ac04888ccb6a09f0b410647d5eff2b2c',entries:[
      ['MonopanInit','MonopanInit',0xdccccc,'fd7bbaa9fc6f01a9fa6702a9f85f03a9'],
      ['MonopanProcess','MonopanProcess',0xdce0d4,'ffc307d1fd7b1aa9fc671ba9f85f1ca9'],
      ['MonopanDeinit','MonopanDeinit',0xdcdecc,'ff8301d1fd7b02a9f71b00f9f65704a9']]},
  };
  function entries(m,spec){
    if(buildId(m)!==spec.id)throw new Error('Wrong library identity '+m.name);
    // Entries are checked against exact source/target ELF dynsym offline.
    // Direct VA+bytes avoids dlsym while a plugin is finishing its load.
    return spec.entries.map(([stage,name,offset,bytes])=>{const p=m.base.add(offset);if(hex(p,16)!==bytes)throw new Error('Wrong entry '+name);return {stage,p};});
  }
  function addModule(m){
    if(["com.xiaomi.plugin.filmnoise.so", "libmialgo_monopan.so"].includes(m.name)&&m.path!=="/data/vendor/camera/leica-moment-nezha28/isolated-v84/nezha28/"+m.name)return;
    if(stopped||installed.has(m.name)||!specs[m.name])return;
    installed.add(m.name);
    const own=[];
    try{
        for(const {stage,p} of entries(m,specs[m.name]))own.push(Interceptor.attach(p,{
          onEnter(args){this.begin=Date.now();this.thread=Process.getCurrentThreadId();this.a0=args[0].toString();this.a1=args[1].toString();send({event:'legend-original-enter',stage,module:m.name,thread:this.thread,a0:this.a0,a1:this.a1});},
          onLeave(ret){const status=ret.toInt32(),key=stage+':'+status;counts[key]=(counts[key]||0)+1;send({event:'legend-original-return',stage,module:m.name,thread:this.thread,a0:this.a0,status,elapsedMs:Date.now()-this.begin});}
        }));
      hooks.push(...own);send({event:'legend-execution-module-ready',module:m.name,buildId:buildId(m),hooks:own.length});
    }catch(e){for(const h of own)h.detach();error('install-'+m.name,e);}
  }
  // Avoid export resolution / interception while the linker is delivering its
  // synchronous load callback. Recheck identity if a queued module disappeared.
  const watcher=Process.attachModuleObserver({onAdded(m){if(!specs[m.name])return;setImmediate(()=>{
    if(stopped)return;
    const current=Process.findModuleByAddress(m.base);
    if(current&&current.base.equals(m.base))addModule(current);
  });}});
  send({event:'legend-execution-observer-ready',readOnly:true,waitsForOriginalPlugins:true});
  rpc.exports={stop(){stopped=true;watcher.detach();for(const h of hooks)h.detach();hooks.length=0;return {readOnly:true,errors,counts,installed:Array.from(installed),executionEvidence:executionEvidence(counts),imageQualityAccepted:false};}};
}

trialStops.push(["observe_legend_execution.js",rpc.exports.stop]);})();
(()=>{
'use strict';
// Read-only: original offcam plugins and target adapter. No dlopen or native calls.
function nameLength(tag, longLength) {
  const n=(tag&1)?longLength:tag>>>1;
  if(!Number.isSafeInteger(n)||n<0||n>256)throw new Error('CreateInfo name bound');
  return n;
}
function ruleCheck(){
  if(nameLength(6,999)!==3||nameLength(1,256)!==256||nameLength(0,999)!==0)throw new Error('Length rule');
  for(const n of [-1,257,Number.MAX_SAFE_INTEGER+1]){
    let rejected=false;try{nameLength(1,n);}catch(_){rejected=true;}if(!rejected)throw new Error('Length bound rule');
  }
  return {passed:true,cases:6};
}
if(typeof Process==='undefined')console.log(JSON.stringify(ruleCheck()));
else{
  ruleCheck();
  const hooks=[],installed=new Set(),counts={};let stopped=false,errors=0;
  function hex(p,n){return Array.from(new Uint8Array(p.readByteArray(n)),b=>b.toString(16).padStart(2,'0')).join('');}
  function buildId(m){
    const b=m.base;if(b.readU32()!==0x464c457f||b.add(4).readU8()!==2||b.add(5).readU8()!==1)throw new Error('ELF identity');
    const off=Number(b.add(32).readU64()),size=b.add(54).readU16(),count=b.add(56).readU16();if(off>4096||size!==56||count>32)throw new Error('ELF headers bound');
    for(let i=0;i<count;i++){
      const ph=b.add(off+i*size);if(ph.readU32()!==4)continue;
      const va=Number(ph.add(16).readU64()),n=Number(ph.add(40).readU64());if(n>4096)throw new Error('ELF notes bound');
      for(let j=0;j+12<=n;){
        const p=b.add(va+j),a=p.readU32(),d=p.add(4).readU32(),t=p.add(8).readU32(),next=12+((a+3)&~3)+((d+3)&~3);
        if(next<12||next>n-j)throw new Error('ELF note size');
        if(t===3&&a===4&&p.add(12).readU32()===0x00554e47&&d>=16&&d<=32)return hex(p.add(16),d);
        j+=next;
      }
    }
    throw new Error('Build ID absent');
  }
  function name(p){
    const tag=p.readU8(),n=nameLength(tag,(tag&1)?Number(p.add(8).readU64()):0);
    if(n===0)return '';
    const data=(tag&1)?p.add(16).readPointer():p.add(1),bytes=new Uint8Array(data.readByteArray(n)),nul=bytes.indexOf(0),length=nul<0?n:nul;
    return length===0?'':data.readUtf8String(length);
  }
  function error(stage,e){errors++;send({event:'offcam-observer-error',stage,error:String(e)});}
  const init='_ZN14OfflineCamBase10initializeEP10CreateInfo16MiaNodeInterface';
  const v2='_ZN14OfflineCamBase14processRequestEP20ProcessRequestInfoV2';
  const common='3f2303d5fd7bbaa9fc6f01a9fa6702a9';
  const specs={
    'com.xiaomi.plugin.offcammfnr.so':{id:'c2ad6a0b1e2026909ce3e89479173aec',entries:[
      ['offcammfnr-init',init,0x30e38,common,3],['offcammfnr-v2',v2,0x3ad3c,common,2]]},
    'com.xiaomi.plugin.offcamformatconvertor.so':{id:'50a4ba45bedc612fcfe1596d99e2dedd',entries:[
      ['offcamformat-init',init,0x2b0dc,common,3],['offcamformat-v2',v2,0x34fe0,common,2]]},
    'com.xiaomi.plugin.offcamjpeg.so':{id:'1c206649e8724e9a99ab17e63ec59c4a',entries:[
      ['offcamjpeg-init',init,0x24bc4,common,3],['offcamjpeg-v2',v2,0x2eac8,common,2]]}
  };
  function addModule(m){
    if(["com.xiaomi.plugin.offcammfnr.so", "com.xiaomi.plugin.offcamformatconvertor.so", "com.xiaomi.plugin.offcamjpeg.so"].includes(m.name)&&m.path!=="/data/vendor/camera/leica-moment-nezha28/isolated-v84/nezha28/"+m.name)return;
    if(stopped||installed.has(m.name)||!specs[m.name])return;
    const spec=specs[m.name],own=[];
    try{
      if(buildId(m)!==spec.id)throw new Error('Wrong library identity '+m.name);
      const entries=spec.entries.map(([stage,,offset,bytes,argc])=>{
        const p=m.base.add(offset);
        if(hex(p,16)!==bytes)throw new Error('Wrong entry '+stage);
        return {stage,p,argc};
      });
      for(const {stage,p,argc} of entries)own.push(Interceptor.attach(p,{
        onEnter(args){
          this.begin=Date.now();this.thread=Process.getCurrentThreadId();this.arguments=Array.from({length:argc},(_,i)=>args[i].toString());
          counts[stage+':enter']=(counts[stage+':enter']||0)+1;
          const item={event:'offcam-original-enter',stage,module:m.name,thread:this.thread,arguments:this.arguments};
          if(stage.endsWith('-init')){
            item.createInfo=args[1].toString();
            try{item.name=name(args[1].add(8));item.createInfoU32AtF8=args[1].add(0xf8).readU32();item.fieldAtF8Meaning='unknown';}
            catch(e){item.createInfoReadError=String(e);error(stage+'-create-info',e);}
          }
          send(item);
        },
        onLeave(ret){
          const status=ret.toInt32(),key=stage+':'+status;counts[key]=(counts[key]||0)+1;
          send({event:'offcam-original-return',stage,module:m.name,thread:this.thread,arguments:this.arguments,status,rawReturn:ret.toString(),elapsedMs:Date.now()-this.begin});
        }
      }));
      hooks.push(...own);installed.add(m.name);
      send({event:'offcam-observer-module-ready',module:m.name,path:m.path,buildId:spec.id,hooks:own.length});
    }catch(e){for(const h of own)h.detach();error('install-'+m.name,e);}
  }
  const watcher=Process.attachModuleObserver({onAdded(m){if(!specs[m.name])return;setImmediate(()=>{
    if(stopped)return;
    const current=Process.findModuleByAddress(m.base);if(current&&current.base.equals(m.base))addModule(current);
  });}});
  send({event:'offcam-observer-ready',readOnly:true,loadsNoPlugins:true,ruleCheck:ruleCheck()});
  rpc.exports={stop(){stopped=true;watcher.detach();for(const h of hooks)h.detach();hooks.length=0;return {readOnly:true,errors,counts,installed:Array.from(installed),imageQualityAccepted:false};}};
}

trialStops.push(["observe_offcam_trial.js",rpc.exports.stop]);})();
(()=>{
'use strict';
// Target engine owns 0x50-byte PreProcessInfo; Nezha offcam reads 0x58 bytes.
// Keep the real algorithm and original argument; use target C2/D2 for an owned clone.
const engineSpec={name:'libmialgoengine.so',id:'175e331d07f597f7defe6f351e59dc49',
  copy:0xe2f70,copyHead:'3f2303d5fd7bbca9f85f01a9f65702a9',
  destroy:0xe3150,destroyHead:'3f2303d5fd7bbea9f44f01a9fd030091',
  requestMapCopy:0x116d10,requestMapCopyHead:'3f2303d5ff8302d1fd7b04a9fc6f05a9',
  requestDestroy:0xdc130,requestDestroyHead:'3f2303d5fd7bbda9f50b00f9f44f02a9'};
const pluginSpecs={
  "com.xiaomi.plugin.jpegrAggr.so":{"id": "53a18ba9a32915174d71b62e06d99180", "preProcess": 0, "request": 113880, "requestHead": "3f2303d5e923b96dfd7b01a9fc6f02a9", "path": "/data/vendor/camera/leica-moment-nezha28/raw-original-100/com.xiaomi.plugin.jpegrAggr.so"},
  "com.xiaomi.plugin.mialgoallinone.so":{"id": "d575eee6a1ea9bd83fb2ff5e3bc61f32", "preProcess": 0, "request": 160796, "requestHead": "3f2303d5fd7bbaa9fc6f01a9fa6702a9", "path": "/data/vendor/camera/leica-moment-nezha28/raw-original-100/com.xiaomi.plugin.mialgoallinone.so"},
  'com.xiaomi.plugin.offcamformatconvertor.so':{id:'50a4ba45bedc612fcfe1596d99e2dedd',preProcess:0x2e064,request:0x32724},
  'com.xiaomi.plugin.offcammfnr.so':{id:'c2ad6a0b1e2026909ce3e89479173aec',preProcess:0x33dc0,request:0x38480},
  'com.xiaomi.plugin.offcamjpeg.so':{id:'1c206649e8724e9a99ab17e63ec59c4a',preProcess:0x27b4c,request:0x20548,requestHead:'3f2303d5ffc304d1eb2b0b6de9230c6d'}
};
const sourceHead='3f2303d5e923b96dfd7b01a9fc6f02a9';
const requestHead='3f2303d5fd7bbaa9fc6f01a9fa6702a9';
const vectorSpec={module:'com.xiaomi.plugin.offcamformatconvertor.so',copy:0x2985c,head:'3f2303d5ff4302d1fd7b05a9f85f06a9'};
function stringCount(begin,end){
  const bytes=end-begin;
  if(!Number.isSafeInteger(bytes)||bytes<0||bytes%24!==0||bytes>24*4096)throw new Error('Request string vector bound');
  return bytes/24;
}
function ruleCheck(){
  const assert=(ok)=>{if(!ok)throw new Error('PreProcess ABI rule');};
  assert(engineSpec.copy!==engineSpec.destroy);
  assert(Object.keys(pluginSpecs).length===5);
  for(const s of Object.values(pluginSpecs))assert(s.id.length===32&&s.preProcess%4===0);
  // The extra owner must fit beyond, and never overwrite, the target's raw pointer.
  const bytes=new Uint8Array(0x58);bytes.fill(0xa5,0,0x50);bytes.fill(0,0x50);
  assert(bytes.length===0x58&&bytes[0x48]===0xa5&&bytes[0x4f]===0xa5&&bytes[0x50]===0&&bytes[0x57]===0);
  assert(stringCount(0,0)===0&&stringCount(0x100,0x148)===3);
  for(const pair of [[2,1],[0,1],[0,24*4097]]){let rejected=false;try{stringCount(...pair);}catch(_){rejected=true;}assert(rejected);}
  return {passed:true,cases:10};
}
if(typeof Process==='undefined')console.log(JSON.stringify(ruleCheck()));
else{
  ruleCheck();
  if(Process.arch!=='arm64'||Process.pointerSize!==8)throw new Error('arm64 ABI required');
  let engine=null,copy=null,destroy=null,requestMapCopy=null,requestDestroy=null,vectorCopy=null,stopRequested=false,stopped=false,active=0,errors=0;
  const hooks=[],installed=new Set(),requestInstalled=new Set(),counts={enter:0,bridged:0,returned:0,privateNonNull:0,sourceCallerSkipped:0,requestEnter:0,requestBridged:0,requestReturned:0,requestPrivateNonNull:0};
  function hex(p,n){return Array.from(new Uint8Array(p.readByteArray(n)),b=>b.toString(16).padStart(2,'0')).join('');}
  function buildId(m){
    const b=m.base;if(b.readU32()!==0x464c457f||b.add(4).readU8()!==2||b.add(5).readU8()!==1)throw new Error('ELF identity');
    const off=Number(b.add(32).readU64()),size=b.add(54).readU16(),count=b.add(56).readU16();
    if(off>4096||size!==56||count>32)throw new Error('ELF headers bound');
    for(let i=0;i<count;i++){
      const ph=b.add(off+i*size);if(ph.readU32()!==4)continue;
      const va=Number(ph.add(16).readU64()),n=Number(ph.add(40).readU64());if(n>4096)throw new Error('ELF notes bound');
      for(let j=0;j+12<=n;){
        const p=b.add(va+j),a=p.readU32(),d=p.add(4).readU32(),t=p.add(8).readU32(),next=12+((a+3)&~3)+((d+3)&~3);
        if(next<12||next>n-j)throw new Error('ELF note size');
        if(t===3&&a===4&&p.add(12).readU32()===0x00554e47&&d>=16&&d<=32)return hex(p.add(16),d);
        j+=next;
      }
    }
    throw new Error('Build ID absent');
  }
  function error(stage,e){errors++;send({event:'offcam-preprocess-abi-error',stage,error:String(e)});}
  function mapShape(p,offset){
    const map=p.add(offset),begin=map.readPointer(),root=map.add(8).readPointer(),count=Number(map.add(16).readU64());
    if(!Number.isSafeInteger(count)||count<0||count>4096)throw new Error('Port map count bound');
    if(count===0){if(!root.isNull()||!begin.equals(map.add(8)))throw new Error('Empty map sentinel');}
    else if(root.isNull()||!root.add(16).readPointer().equals(map.add(8))||begin.equals(map.add(8)))throw new Error('Map root sentinel');
    return count;
  }
  function finishStop(){
    if(!stopRequested||active!==0||stopped)return;
    stopped=true;for(const h of hooks)h.detach();hooks.length=0;
  }
  function readyEngine(m){
    if(buildId(m)!==engineSpec.id)throw new Error('Wrong target engine identity');
    if(hex(m.base.add(engineSpec.copy),16)!==engineSpec.copyHead||hex(m.base.add(engineSpec.destroy),16)!==engineSpec.destroyHead)throw new Error('Wrong target C2/D2 entry');
    if(hex(m.base.add(engineSpec.requestMapCopy),16)!==engineSpec.requestMapCopyHead||hex(m.base.add(engineSpec.requestDestroy),16)!==engineSpec.requestDestroyHead)throw new Error('Wrong target request clone/destroy entry');
    engine=m;
    copy=new NativeFunction(m.base.add(engineSpec.copy),'void',['pointer','pointer']);
    destroy=new NativeFunction(m.base.add(engineSpec.destroy),'void',['pointer']);
    requestMapCopy=new NativeFunction(m.base.add(engineSpec.requestMapCopy),'void',['pointer','pointer','pointer']);
    requestDestroy=new NativeFunction(m.base.add(engineSpec.requestDestroy),'void',['pointer']);
    send({event:'offcam-preprocess-abi-engine-ready',module:m.name,buildId:engineSpec.id,copy:engineSpec.copy,destroy:engineSpec.destroy});
  }
  // BEGIN JPEG_REQUEST_DIAGNOSTIC: read-only, existing whole-entry hook only.
  const jpegRequestDiagnostics={seen:0,logged:0,errors:0,limit:8,filterChanged:false};
  function diagnosticModule(address){
    const m=Process.findModuleByAddress(address);
    return m?{name:m.name,path:m.path,base:m.base.toString(),offset:address.sub(m.base).toString(),targetEngine:m.base.equals(engine.base)}:null;
  }
  function diagnosticWord(request,offset){
    if(request.isNull())return {read:false,reason:'null-request'};
    const field=request.add(offset),canonical=field.and(ptr('0x00ffffffffffffff'));
    if(!canonical.and(ptr(7)).isNull())return {read:false,reason:'unaligned',address:field.toString()};
    const range=Process.findRangeByAddress(canonical);
    if(!range||!range.protection.includes('r')||!Number.isSafeInteger(range.size)||range.size<8||
      canonical.compare(range.base)<0||canonical.add(8).compare(range.base.add(range.size))>0)
      return {read:false,reason:'unreadable-8-byte-span',address:field.toString()};
    // Only range lookup removes the allocation tag; the actual read preserves it.
    return {read:true,address:field.toString(),value:field.readPointer().toString()};
  }
  function observeJpegRequest(m,entry,args,rawReturn){
    if(m.name!=='com.xiaomi.plugin.offcamjpeg.so')return;
    jpegRequestDiagnostics.seen++;
    if(jpegRequestDiagnostics.logged>=jpegRequestDiagnostics.limit)return;
    jpegRequestDiagnostics.logged++;
    try{
      const rawModule=diagnosticModule(rawReturn),stripAvailable=typeof rawReturn.strip==='function';
      const stripped=stripAvailable?rawReturn.strip():null,strippedModule=stripped?diagnosticModule(stripped):null;
      const originalFilterAllows=!!(rawModule&&rawModule.targetEngine);
      send({event:'offcam-jpeg-request-caller-diagnostic',sequence:jpegRequestDiagnostics.seen,
        thread:Process.getCurrentThreadId(),installedModule:{name:m.name,path:m.path,base:m.base.toString(),buildId:pluginSpecs[m.name].id},
        entry:entry.toString(),currentEntryModule:diagnosticModule(entry),engineBase:engine.base.toString(),
        rawReturn:rawReturn.toString(),rawCaller:rawModule,stripAvailable,
        strippedReturn:stripped?stripped.toString():null,strippedCaller:strippedModule,
        originalFilterAllows,skipReason:originalFilterAllows?null:(rawModule?'raw-caller-other-module':'raw-caller-unmapped'),
        stripWouldAllow:!!(strippedModule&&strippedModule.targetEngine),filterChanged:false,
        request:args[1].toString(),privatePointer70:diagnosticWord(args[1],0x70),
        adjacentWord78:diagnosticWord(args[1],0x78),
        adjacentWord78Meaning:'outside target 0x78-byte request; adjacent word, not a validated target field',
        readsOnly:true,metadataWrite:false});
    }catch(e){
      jpegRequestDiagnostics.errors++;
      try{send({event:'offcam-jpeg-request-caller-diagnostic-error',sequence:jpegRequestDiagnostics.seen,error:String(e),filterChanged:false});}catch(_){}
    }
  }
  // END JPEG_REQUEST_DIAGNOSTIC
  function addRequestPlugin(m){
    if(!pluginSpecs[m.name]||m.path!==(pluginSpecs[m.name].path||"/data/vendor/camera/leica-moment-nezha28/isolated-v84/nezha28/"+m.name))return;
    if(stopRequested||requestInstalled.has(m.name)||!pluginSpecs[m.name]||!vectorCopy)return;
    if(pluginSpecs[m.name].path&&m.path!==pluginSpecs[m.name].path)return;
    try{
      const spec=pluginSpecs[m.name],entry=m.base.add(spec.request);
      if(buildId(m)!==spec.id||hex(entry,16)!==(spec.requestHead||requestHead))throw new Error('Wrong source request identity/entry');
      const h=Interceptor.attach(entry,{
        onEnter(args){
          counts.requestEnter++;
          observeJpegRequest(m,entry,args,this.returnAddress); // JPEG_REQUEST_DIAGNOSTIC_CALL
          const caller=Process.findModuleByAddress(this.returnAddress);
          if(!caller||!caller.base.equals(engine.base)){counts.sourceCallerSkipped++;return;}
          let constructed=false;
          try{
            const original=args[1],inputCount=mapShape(original,0),outputCount=mapShape(original,0x18);
            const begin=original.add(0x30).readPointer(),end=original.add(0x38).readPointer();
            const names=stringCount(0,Number(end.sub(begin).toString()));
            const shadow=Memory.alloc(0x80);shadow.writeByteArray(new Uint8Array(0x80));
            shadow.writePointer(shadow.add(8));shadow.add(0x18).writePointer(shadow.add(0x20));
            this.shadow=shadow;constructed=true;
            Memory.copy(shadow.add(0x48),original.add(0x48),0x30);
            requestMapCopy(shadow,original.readPointer(),original.add(8));
            requestMapCopy(shadow.add(0x18),original.add(0x18).readPointer(),original.add(0x20));
            vectorCopy(shadow.add(0x30),begin,end,names);
            if(mapShape(shadow,0)!==inputCount||mapShape(shadow,0x18)!==outputCount||
              stringCount(0,Number(shadow.add(0x38).readPointer().sub(shadow.add(0x30).readPointer()).toString()))!==names||
              !shadow.add(0x70).readPointer().equals(original.add(0x70).readPointer())||!shadow.add(0x78).readPointer().isNull())throw new Error('Target request clone shape mismatch');
            const privatePtr=shadow.add(0x70).readPointer(),operation=args[0].add(0x8c).readU32();
            this.detail={module:m.name,thread:Process.getCurrentThreadId(),caller:this.returnAddress.sub(engine.base).toString(),original:original.toString(),shadow:shadow.toString(),inputCount,outputCount,names,operation,privatePointer:privatePtr.toString(),privateOwner:'0x0'};
            if(!privatePtr.isNull())counts.requestPrivateNonNull++;
            this.started=Date.now();this.requestBridged=true;active++;counts.requestBridged++;args[1]=shadow;
            send({event:'offcam-request-abi-enter',...this.detail});
          }catch(e){
            if(constructed)try{requestDestroy(this.shadow);}catch(cleanup){error('request-clone-cleanup',cleanup);}
            this.shadow=null;error('request-bridge-'+m.name,e);
          }
        },
        onLeave(ret){
          if(!this.requestBridged)return;
          try{
            send({event:'offcam-request-abi-return',...this.detail,status:ret.toInt32(),elapsedMs:Date.now()-this.started});
            requestDestroy(this.shadow);counts.requestReturned++;
          }catch(e){error('request-destroy-'+m.name,e);}
          finally{this.shadow=null;active--;finishStop();}
        }
      });
      hooks.push(h);requestInstalled.add(m.name);
      send({event:'offcam-request-abi-module-ready',module:m.name,buildId:spec.id,offset:spec.request});
    }catch(e){error('request-install-'+m.name,e);}
  }
  function readyRequestClones(){
    if(!vectorCopy){
      const m=Process.enumerateModules().find(m=>m.path==="/data/vendor/camera/leica-moment-nezha28/isolated-v84/nezha28/"+vectorSpec.module);if(!m)return;
      if(buildId(m)!==pluginSpecs[m.name].id||hex(m.base.add(vectorSpec.copy),16)!==vectorSpec.head)throw new Error('Wrong source string vector clone identity/entry');
      vectorCopy=new NativeFunction(m.base.add(vectorSpec.copy),'void',['pointer','pointer','pointer','uint64']);
    }
    for(const m of Process.enumerateModules())if(pluginSpecs[m.name])addRequestPlugin(m);
  }
  function addPlugin(m){
    if(!pluginSpecs[m.name]||m.path!==(pluginSpecs[m.name].path||"/data/vendor/camera/leica-moment-nezha28/isolated-v84/nezha28/"+m.name))return;
    if(stopRequested||installed.has(m.name)||!pluginSpecs[m.name]||pluginSpecs[m.name].preProcess===0)return;
    try{
      if(!engine){const e=Process.findModuleByName(engineSpec.name);if(!e)throw new Error('Target engine absent');readyEngine(e);}
      const s=pluginSpecs[m.name],entry=m.base.add(s.preProcess);
      if(buildId(m)!==s.id||hex(entry,16)!==sourceHead)throw new Error('Wrong source plugin identity/entry');
      const h=Interceptor.attach(entry,{
        onEnter(args){
          counts.enter++;
          // Source V1 can call its own preProcess with a correct 0x58 object.
          const caller=Process.findModuleByAddress(this.returnAddress);
          if(!caller||!caller.base.equals(engine.base)){counts.sourceCallerSkipped++;return;}
          let constructed=false;
          try{
            const original=args[1],inputCount=mapShape(original,0),outputCount=mapShape(original,0x18);
            const shadow=Memory.alloc(0x58);shadow.add(0x50).writePointer(ptr(0));
            this.shadow=shadow;
            copy(shadow,original);constructed=true;
            shadow.add(0x50).writePointer(ptr(0));
            if(mapShape(shadow,0)!==inputCount||mapShape(shadow,0x18)!==outputCount||
              !shadow.add(0x30).readPointer().equals(original.add(0x30).readPointer())||
              !shadow.add(0x38).readPointer().equals(original.add(0x38).readPointer())||
              !shadow.add(0x40).readPointer().equals(original.add(0x40).readPointer())||
              !shadow.add(0x48).readPointer().equals(original.add(0x48).readPointer()))throw new Error('Target clone shape mismatch');
            const privatePtr=shadow.add(0x48).readPointer(),operation=args[0].add(0x8c).readU32();
            this.detail={module:m.name,thread:Process.getCurrentThreadId(),caller:this.returnAddress.sub(engine.base).toString(),original:original.toString(),shadow:shadow.toString(),inputCount,outputCount,operation,privatePointer:privatePtr.toString(),privateOwner:'0x0'};
            if(!privatePtr.isNull())counts.privateNonNull++;
            this.started=Date.now();this.bridged=true;active++;counts.bridged++;args[1]=shadow;
            send({event:'offcam-preprocess-abi-enter',...this.detail});
          }catch(e){
            if(constructed)try{destroy(this.shadow);}catch(cleanup){error('clone-cleanup',cleanup);}
            this.shadow=null;error('bridge-'+m.name,e);
          }
        },
        onLeave(ret){
          if(!this.bridged)return;
          try{
            send({event:'offcam-preprocess-abi-return',...this.detail,status:ret.toInt32(),elapsedMs:Date.now()-this.started});
            destroy(this.shadow);counts.returned++;
          }catch(e){error('destroy-'+m.name,e);}
          finally{this.shadow=null;active--;finishStop();}
        }
      });
      hooks.push(h);installed.add(m.name);
      send({event:'offcam-preprocess-abi-module-ready',module:m.name,path:m.path,buildId:s.id,offset:s.preProcess});
    }catch(e){error('install-'+m.name,e);}
  }
  // Validate the clone implementation before installing any source hook.
  const currentEngine=Process.findModuleByName(engineSpec.name);
  if(!currentEngine)throw new Error('Target engine must already be loaded');
  readyEngine(currentEngine);
  const watcher=Process.attachModuleObserver({onAdded(m){if(!pluginSpecs[m.name])return;setImmediate(()=>{
    if(stopRequested)return;const current=Process.findModuleByAddress(m.base);if(current&&current.base.equals(m.base)){
      addPlugin(current);if(pluginSpecs[m.name])try{readyRequestClones();}catch(e){error('request-clones-ready',e);}
    }
  });}});
  send({event:'offcam-preprocess-abi-ready',loadsNoPlugins:true,originalAlgorithm:true,ruleCheck:ruleCheck(),privatePointerLifetime:'borrowed; M3 trial only, M9 retention still requires validation'});
  rpc.exports={stop(){stopRequested=true;watcher.detach();finishStop();return {stopped,deferred:!stopped,active,errors,counts,installed:Array.from(installed),requestInstalled:Array.from(requestInstalled),imageQualityAccepted:false,jpegRequestDiagnostics};}};
}

trialStops.push(["legend_offcam_preprocess_abi_jpeg_trial.js",rpc.exports.stop]);})();
(()=>{
'use strict';
// Read-only target B2Y observation. No native calls, dlopen, metadata writes or graph edits.
const targetB2Y={name:'com.xiaomi.plugin.offcamb2y.so',id:'a6ccbe212027b8231792086ddae128a2',entries:{
  gate:[0x2555c,'3f2303d5ff0306d1fd7b12a9fc6f13a9'],
  smartAERead:[0x2566c,'146544b99f3e0071a86d005428008052'],
  ultraHDR:[0x27308,'3f2303d5ff8301d1fd7b03a9f52300f9'],
  request:[0x2c624,'3f2303d5fd7bbea9f44f01a9fd030091']
}};
function boundedNameLength(tag,longLength){
  const n=(tag&1)?longLength:tag>>>1;
  if(!Number.isSafeInteger(n)||n<0||n>256)throw new Error('Instance name bound');
  return n;
}
function vectorCount(bytes){
  if(!Number.isSafeInteger(bytes)||bytes<0||bytes%0x110!==0||bytes>0x110*256)throw new Error('ImageParams vector bound');
  return bytes/0x110;
}
function ruleCheck(){
  if(boundedNameLength(8,999)!==4||boundedNameLength(1,33)!==33||vectorCount(0)!==0||vectorCount(0x440)!==4)throw new Error('GainMap observer rule');
  for(const n of [-1,1,0x110*257]){let rejected=false;try{vectorCount(n);}catch(_){rejected=true;}if(!rejected)throw new Error('Vector bound rule');}
  let rejected=false;try{boundedNameLength(1,257);}catch(_){rejected=true;}if(!rejected)throw new Error('Name bound rule');
  return {passed:true,cases:8};
}
if(typeof Process==='undefined')console.log(JSON.stringify(ruleCheck()));
else{
  ruleCheck();if(Process.arch!=='arm64'||Process.pointerSize!==8)throw new Error('arm64 ABI required');
  const hooks=[],gateThreads=new Map(),counts={gates:0,smartAEReads:0,ultraHDRReads:0,requests:0,errors:0};
  let stopped=false,ready=false,attempted=false,sequence=0;
  function hex(p,n){return Array.from(new Uint8Array(p.readByteArray(n)),b=>b.toString(16).padStart(2,'0')).join('');}
  function buildId(m){
    const b=m.base;if(b.readU32()!==0x464c457f||b.add(4).readU8()!==2||b.add(5).readU8()!==1)throw new Error('ELF identity');
    const off=Number(b.add(32).readU64()),size=b.add(54).readU16(),count=b.add(56).readU16();if(off>4096||size!==56||count>32)throw new Error('ELF headers bound');
    for(let i=0;i<count;i++){
      const ph=b.add(off+i*size);if(ph.readU32()!==4)continue;
      const va=Number(ph.add(16).readU64()),n=Number(ph.add(40).readU64());if(n>4096)throw new Error('ELF notes bound');
      for(let j=0;j+12<=n;){
        const p=b.add(va+j),a=p.readU32(),d=p.add(4).readU32(),t=p.add(8).readU32(),next=12+((a+3)&~3)+((d+3)&~3);
        if(next<12||next>n-j)throw new Error('ELF note size');
        if(t===3&&a===4&&p.add(12).readU32()===0x00554e47&&d>=16&&d<=32)return hex(p.add(16),d);
        j+=next;
      }
    }
    throw new Error('Build ID absent');
  }
  function name(object){
    const p=object.add(0xb8),tag=p.readU8(),n=boundedNameLength(tag,(tag&1)?Number(p.add(8).readU64()):0);
    if(n===0)return '';const data=(tag&1)?p.add(16).readPointer():p.add(1);
    const bytes=new Uint8Array(data.readByteArray(n)),nul=bytes.indexOf(0),length=nul<0?n:nul;
    return length===0?'':data.readUtf8String(length);
  }
  function error(stage,e){counts.errors++;send({event:'gainmap-observer-error',stage,error:String(e)});}
  function currentGate(){const stack=gateThreads.get(Process.getCurrentThreadId());return stack&&stack[stack.length-1];}
  function nextNode(node,end){
    const right=node.add(8).readPointer();let p=node;
    if(!right.isNull()){
      p=right;for(let i=0;i<64;i++){const left=p.readPointer();if(left.isNull())return p;p=left;}
    }else{
      for(let i=0;i<64;i++){const parent=p.add(16).readPointer();if(parent.equals(end)||!parent.add(8).readPointer().equals(p))return parent;p=parent;}
    }
    throw new Error('Port map iterator bound');
  }
  function ports(map){
    const size=Number(map.add(16).readU64());if(!Number.isSafeInteger(size)||size<0||size>64)throw new Error('Port map size bound');
    const end=map.add(8),items=[],seen=new Set();let node=map.readPointer();
    for(let i=0;i<size;i++){
      if(node.isNull()||node.equals(end)||seen.has(node.toString()))throw new Error('Port map iterator shape');
      seen.add(node.toString());const begin=node.add(0x28).readPointer(),finish=node.add(0x30).readPointer();
      const count=vectorCount(Number(finish.sub(begin).toString())),samples=[];
      for(let j=0;j<Math.min(count,2);j++){
        const image=begin.add(j*0x110);
        samples.push({headWords:Array.from({length:4},(_,k)=>image.add(k*4).readU32()),metadata40:image.add(0x40).readPointer().toString(),metadata50:image.add(0x50).readPointer().toString()});
      }
      items.push({port:node.add(0x20).readU32(),buffers:count,samples});node=nextNode(node,end);
    }
    if(!node.equals(end))throw new Error('Port map size mismatch');return {size,ports:items};
  }
  function install(m){
    if(stopped||attempted||m.name!==targetB2Y.name)return;attempted=true;
    try{
      if(buildId(m)!==targetB2Y.id)throw new Error('Wrong target B2Y identity');
      const entries={};for(const [key,[offset,bytes]] of Object.entries(targetB2Y.entries)){
        const p=m.base.add(offset);if(hex(p,16)!==bytes)throw new Error('Wrong target B2Y entry '+key);entries[key]=p;
      }
      hooks.push(Interceptor.attach(entries.gate,{
        onEnter(args){
          this.thread=Process.getCurrentThreadId();this.frame={id:++sequence,thread:this.thread,object:args[0].toString(),algotype:null,ultraHDR:null};
          const stack=gateThreads.get(this.thread)||[];stack.push(this.frame);gateThreads.set(this.thread,stack);counts.gates++;
          try{this.frame.instance=name(args[0]);this.frame.metadata=args[1].add(0x18).readPointer().toString();send({event:'gainmap-b2y-gate-enter',...this.frame});}catch(e){error('gate-enter',e);}
        },
        onLeave(ret){
          try{send({event:'gainmap-b2y-gate-return',...this.frame,enabled:(ret.toInt32()&1)!==0,rawReturn:ret.toInt32()});}
          finally{const stack=gateThreads.get(this.thread);if(stack){stack.pop();if(stack.length===0)gateThreads.delete(this.thread);}}
        }
      }));
      hooks.push(Interceptor.attach(entries.smartAERead,{onEnter(){
        const frame=currentGate();if(!frame)return;
        try{const blob=this.context.x8;frame.algotype=blob.add(0x464).readU32();counts.smartAEReads++;send({event:'gainmap-b2y-smartae',...frame,key:'xiaomi.ai.asd.SmartAE',blob:blob.toString(),offset:0x464});}catch(e){error('smartae-read',e);}
      }}));
      hooks.push(Interceptor.attach(entries.ultraHDR,{
        onEnter(){this.frame=currentGate();},
        onLeave(ret){if(!this.frame)return;this.frame.ultraHDR=(ret.toInt32()&1)!==0;counts.ultraHDRReads++;send({event:'gainmap-b2y-ultrahdr',...this.frame,key:'com.xiaomi.ultraHDR.enabled',enabled:this.frame.ultraHDR});}
      }));
      hooks.push(Interceptor.attach(entries.request,{
        onEnter(args){
          this.detail={id:++sequence,thread:Process.getCurrentThreadId(),object:args[0].toString(),request:args[1].toString()};this.started=Date.now();counts.requests++;
          try{this.detail.instance=name(args[0]);this.detail.input=ports(args[1]);this.detail.output=ports(args[1].add(0x18));send({event:'gainmap-b2y-request-enter',...this.detail});}catch(e){error('request-enter',e);}
        },
        onLeave(ret){send({event:'gainmap-b2y-request-return',...this.detail,status:ret.toInt32(),elapsedMs:Date.now()-this.started});}
      }));
      ready=true;send({event:'gainmap-observer-ready',readOnly:true,nativeCalls:false,loadsNoPlugins:true,module:m.name,buildId:targetB2Y.id,hooks:hooks.length,ruleCheck:ruleCheck()});
    }catch(e){for(const h of hooks)h.detach();hooks.length=0;error('install',e);}
  }
  const watcher=Process.attachModuleObserver({onAdded(m){if(m.name!==targetB2Y.name)return;setImmediate(()=>{
    if(stopped)return;const current=Process.findModuleByName(m.name);if(current&&current.base.equals(m.base))install(current);
  });}});
  rpc.exports={stop(){stopped=true;watcher.detach();for(const h of hooks)h.detach();hooks.length=0;return {readOnly:true,ready,attempted,counts};}};
}

trialStops.push(["observe_gainmap_trial.js",rpc.exports.stop]);})();
(()=>{
'use strict';
// Ponytail full: same native Final selector, published through one guarded data slot.
// Explicit RPC load; never invoke the loader from loader/interceptor callbacks.
const LEGEND_PRUNER_ROOT='/data/vendor/camera/leica-moment-nezha28/m9-runtime';
const LEGEND_PRUNER_ENGINE_ID='175e331d07f597f7defe6f351e59dc49';
const LEGEND_PRUNER_TARGET_ID='ed40a5691e14de11b6e69dedbf900a43';
const LEGEND_PRUNER_SOURCE_ID='30642adbe0c90d1e7786bf5ed493b1bc';
const LEGEND_PRUNER_WRAPPER_ID='1e4324525c32df80ae4613d9f2a0210d';
const LEGEND_FINAL_SELECTOR_ID='a3cd2c6dc0cfafd3ffedb353ea4817ecfa5a858e';
const LEGEND_FINAL_SELECTOR_SHA='5148d2a54f9a48325a92bce461c777883344226e3b8f988cf04c89c14ac11a39';
function legendPrunerRoute(name,relativeReturn){
  return relativeReturn===0x137890&&(name==='legendsnapshot'||name==='legendmonopansnapshot');
}
function legendPrunerRuleCheck(){
  const cases=[['legendsnapshot',0x137890,true],['legendmonopansnapshot',0x137890,true],
    ['snapshot',0x137890,false],['legendmonopansnapshot.extra',0x137890,false],
    ['legendsnapshot\0',0x137890,false],['legendsnapshot',0x123edc,false],
    ['',0x137890,false],['LegendSnapshot',0x137890,false]];
  for(const [name,ret,want] of cases)if(legendPrunerRoute(name,ret)!==want)throw new Error('Legend pruner route '+name);
  return {passed:true,cases:cases.length};
}
// BEGIN guarded native Final vtable publication candidate.
const legendPrunerVtableSpec={vtable:0x64008,addressPoint:0x64018,slot:0x64048,methodOffset:0x30,original:0x5ba0c,vtableGot:0x644f0,
  targetBuildId:LEGEND_PRUNER_TARGET_ID,engineCaller:0x137890,slotRelocationType:257};
function legendPrunerPublishSlot(slot,original,entry,setTarget,protect,page,pageSize,protection,state){
  if(!slot.readPointer().equals(original))throw new Error('Original Final slot changed before configure');
  if(setTarget(original)!==0)throw new Error('Native original Final rejected');
  state.targetPrepared=true;
  if(!protect(page,pageSize,'rw-'))throw new Error('Final slot page write protection rejected');
  let failure=null;
  try{
    if(!slot.readPointer().equals(original))throw new Error('Original Final slot changed before publish');
    state.publicationAttempted=true; // Keep ownership even if the write throws after changing memory.
    slot.writePointer(entry);state.published=true;
    if(!slot.readPointer().equals(entry))throw new Error('Final slot publication readback');
  }catch(e){failure=e;}
  try{state.protectionRestored=protect(page,pageSize,protection)===true;}
  catch(e){state.protectionRestored=false;if(!failure)failure=e;}
  if(!state.protectionRestored&&!failure)failure=new Error('Final slot original page protection restore rejected');
  if(failure)throw failure;
  return state;
}
if(typeof module!=='undefined'&&module.exports)module.exports={spec:legendPrunerVtableSpec,publish:legendPrunerPublishSlot,route:legendPrunerRoute};
// END guarded native Final vtable publication candidate.
if(typeof Process==='undefined')console.log(JSON.stringify(legendPrunerRuleCheck()));
else{
  legendPrunerRuleCheck();
  const legendPrunerRetained=[],legendPrunerHandles=[];
  const legendPrunerCounts={targetCalls:0,selected:0,completed:0,skipped:0,errors:0,active:0,observedSourceEntries:0,observedSourceReturns:0};
  let legendPrunerAttempted=false,legendPrunerLoaded=false,legendPrunerStopped=false,legendPrunerHook=null,legendPrunerWatcher=null;
  let legendPrunerSourceObserver=null,legendPrunerDisable=null,legendPrunerCounterAddress=null;
  function legendPrunerText(s){const p=Memory.allocUtf8String(s);legendPrunerRetained.push(p);return p;}
  function legendPrunerHex(p,n){return Array.from(new Uint8Array(p.readByteArray(n)),b=>b.toString(16).padStart(2,'0')).join('');}
  function legendPrunerId(module){
    const b=module.base;
    if(b.readU32()!==0x464c457f||b.add(4).readU8()!==2||b.add(5).readU8()!==1)throw new Error('ELF64 LE');
    const off=Number(b.add(32).readU64()),size=b.add(54).readU16(),count=b.add(56).readU16();
    if(off>4096||size!==56||count>32)throw new Error('ELF header bounds');
    for(let i=0;i<count;i++){
      const ph=b.add(off+i*size);if(ph.readU32()!==4)continue;
      const va=Number(ph.add(16).readU64()),n=Number(ph.add(40).readU64());if(n>4096)throw new Error('ELF note bound');
      for(let j=0;j+12<=n;){
        const p=b.add(va+j),a=p.readU32(),d=p.add(4).readU32(),t=p.add(8).readU32(),next=12+((a+3)&~3)+((d+3)&~3);
        if(next<12||next>n-j)throw new Error('Malformed ELF note');
        if(t===3&&a===4&&p.add(12).readU32()===0x00554e47&&d>=8&&d<=32)return legendPrunerHex(p.add(16),d);
        j+=next;
      }
    }
    throw new Error('Build ID absent '+module.path);
  }
  function legendPrunerModule(path,id){
    const found=Process.enumerateModules().filter(m=>m.path===path);
    if(found.length!==1||legendPrunerId(found[0])!==id)throw new Error('Exact module path/ID '+path);
    return found[0];
  }
  function legendPrunerGuard(module,id,offset,bytes){
    const address=module.base.add(offset);
    if(legendPrunerId(module)!==id||legendPrunerHex(address,16)!==bytes)throw new Error('Exact entry guard '+module.path+' '+offset.toString(16));
    return address;
  }
  function legendPrunerString(p){
    if(p.isNull())throw new Error('Null pipeline string');
    const first=p.readU8(),long=(first&1)!==0,n=long?Number(p.add(8).readU64()):first>>>1;
    if(!Number.isInteger(n)||n<0||n>192)throw new Error('Pipeline string bound');
    return n===0?'':(long?p.add(16).readPointer():p.add(1)).readUtf8String(n);
  }
  function legendPrunerState(args){
    if(args.slice(1).some(p=>p.isNull()))throw new Error('Null original pruner argument');
    const metadata=args[2].readPointer(),owner=args[2].add(8).readPointer();
    if(metadata.isNull())throw new Error('Null original metadata');
    const begin=args[3].readPointer(),end=args[3].add(8).readPointer(),bytes=Number(end.sub(begin));
    if(!Number.isSafeInteger(bytes)||bytes<0||bytes%24!==0||bytes>24*4096)throw new Error('Disabled node vector bound');
    const through=Number(args[4].add(16).readU64()),disabledPorts=Number(args[5].add(16).readU64());
    if(!Number.isSafeInteger(through)||through<0||through>4096||!Number.isSafeInteger(disabledPorts)||disabledPorts<0||disabledPorts>4096)
      throw new Error('Original pruner map bound');
    return {metadata:metadata.toString(),metadataOwner:owner.toString(),disabledNodes:bytes/24,throughPaths:through,disabledPorts};
  }
  function legendPrunerSync(){
    if(legendPrunerCounterAddress)for(const [i,key] of ['targetCalls','selected','completed','skipped','active'].entries()){
      const n=Number(legendPrunerCounterAddress.add(i*8).readU64());if(!Number.isSafeInteger(n))throw new Error('Native counter bound');legendPrunerCounts[key]=n;
    }
    return {...legendPrunerCounts};
  }
  rpc.exports={
    load(){
      if(legendPrunerAttempted||legendPrunerStopped)throw new Error('Load once; restart provider before retry/unload');
      legendPrunerAttempted=true;
      const engine=legendPrunerModule('/odm/lib64/libmialgoengine.so',LEGEND_PRUNER_ENGINE_ID);
      legendPrunerGuard(engine,LEGEND_PRUNER_ENGINE_ID,0x13788c,'c0023fd6fbef40f97b0100b461230091');
      legendPrunerGuard(engine,LEGEND_PRUNER_ENGINE_ID,0x137890,'fbef40f97b0100b46123009100008092');
      const libdl=Module.load('libdl_android.so');
      const create=new NativeFunction(libdl.getExportByName('android_create_namespace'),'pointer',['pointer','pointer','pointer','uint64','pointer','pointer']);
      const link=new NativeFunction(libdl.getExportByName('android_link_namespaces'),'bool',['pointer','pointer','pointer']);
      const load=new NativeFunction(Module.getGlobalExportByName('android_dlopen_ext'),'pointer',['pointer','int','pointer']);
      const error=new NativeFunction(Module.getGlobalExportByName('dlerror'),'pointer',[]);
      function lastError(){const p=error();return p.isNull()?'no dlerror':p.readCString();}
      const directory=LEGEND_PRUNER_ROOT+'/lib';
      const namespace=create(legendPrunerText('nezha28_legend_pruner_trial'),legendPrunerText(directory),legendPrunerText(''),1,legendPrunerText(LEGEND_PRUNER_ROOT),ptr(0));
      if(namespace.isNull())throw new Error('Namespace create: '+lastError());
      const shared=['libc.so','libm.so','libdl.so','liblog.so','libz.so','libcutils.so','libutils.so','libcamera_metadata.so',
        'libcom.xiaomi.pluginutils.so','libcom.xiaomi.metadatautils.so','libcom.xiaomi.debug.so','com.xiaomi.camdfx.so','libcamlog.so',
        'libcom.xiaomi.cam.miexifmgr.so','libcameraopt_stub.so','libc++.so','libOpenCL.so','libcdsprpc.so','libmicamera_adapter.so'];
      if(!link(namespace,ptr(0),legendPrunerText(shared.join(':'))))throw new Error('Namespace link: '+lastError());
      const ext=Memory.alloc(48);legendPrunerRetained.push(ext);ext.writeByteArray(new Uint8Array(48));ext.writeU64(0x200);ext.add(40).writePointer(namespace);
      for(const file of ['libmetatagwrapper.so','libmialgoengine_custom.so','libnezha28_legend_final_selector.so']){
        const handle=load(legendPrunerText(directory+'/'+file),2,ext);
        if(handle.isNull())throw new Error('Private load '+file+': '+lastError());
        legendPrunerHandles.push({file,handle});
      }
      legendPrunerModule(directory+'/libmetatagwrapper.so',LEGEND_PRUNER_WRAPPER_ID);
      const source=legendPrunerModule(directory+'/libmialgoengine_custom.so',LEGEND_PRUNER_SOURCE_ID);
      const getInstanceAddress=legendPrunerGuard(source,LEGEND_PRUNER_SOURCE_ID,0x126a4,'3f2303d5fd7bbea9f30b00f9fd030091');
      const getPrunerAddress=legendPrunerGuard(source,LEGEND_PRUNER_SOURCE_ID,0x149c8,'3f2303d5fd7bbea9f30b00f9fd030091');
      const legendAddress=legendPrunerGuard(source,LEGEND_PRUNER_SOURCE_ID,0x510ec,'3f2303d5ffc303d1fd7b09a9fc6f0aa9');
      const sourceFinalAddress=legendPrunerGuard(source,LEGEND_PRUNER_SOURCE_ID,0x64e4c,'3f2303d5ff4302d1fd7b04a9f92b00f9');
      const sourceFinalCallees=[];
      for(const [name,got,va] of [['UltraHDR',0x68818,0x54d60],['SuperHD',0x68810,0x52678],['Legend',0x68808,0x510ec]]){
        const actual=source.base.add(got).readPointer(),expected=source.base.add(va);
        if(!actual.equals(expected))throw new Error('Source Final callee interposition '+name);
        sourceFinalCallees.push({name,got:source.base.add(got).toString(),actual:actual.toString()});
      }
      const getInstance=new NativeFunction(getInstanceAddress,'pointer',[]);
      const getPruner=new NativeFunction(getPrunerAddress,'pointer',['pointer']);
      const manager=getInstance();
      if(!manager.equals(source.base.add(0x6c008))||!manager.readPointer().equals(source.base.add(0x68140)))throw new Error('Source manager singleton/vptr');
      const pruner=getPruner(manager);
      if(pruner.isNull()||!pruner.readPointer().equals(source.base.add(0x68180))||!manager.add(8).readPointer().equals(pruner))throw new Error('Source pruner factory/vptr');
      const selector=legendPrunerModule(directory+'/libnezha28_legend_final_selector.so',LEGEND_FINAL_SELECTOR_ID);
      const prepareAddress=legendPrunerGuard(selector,LEGEND_FINAL_SELECTOR_ID,0x449c,'800100b4e80300aa1f0440f200008012');
      const setTargetAddress=legendPrunerGuard(selector,LEGEND_FINAL_SELECTOR_ID,0x44fc,'200100b41f2003d56813041008fddfc8');
      const selectAddress=legendPrunerGuard(selector,LEGEND_FINAL_SELECTOR_ID,0x4544,'fd7bbea9f30b00f9fd030091ff2003d5');
      const disableAddress=legendPrunerGuard(selector,LEGEND_FINAL_SELECTOR_ID,0x46c4,'4800009008611e911ffd9fc848000090');
      const statsAddress=legendPrunerGuard(selector,LEGEND_FINAL_SELECTOR_ID,0x46e0,'4000009000801e911f2003d5c0035fd6');
      const prepare=new NativeFunction(prepareAddress,'int',['pointer','pointer','pointer']);
      const setTarget=new NativeFunction(setTargetAddress,'int',['pointer']);
      legendPrunerDisable=new NativeFunction(disableAddress,'uint64',[]);
      const stats=new NativeFunction(statsAddress,'pointer',[]);
      if(prepare(engine.base.add(0x137890),sourceFinalAddress,pruner)!==0)throw new Error('Native Final prepare rejected');
      legendPrunerCounterAddress=stats();if(legendPrunerCounterAddress.isNull())throw new Error('Native counter address');
      legendPrunerRetained.push(engine,source,selector,manager,pruner,prepare,setTarget,stats,legendPrunerDisable);
      legendPrunerSourceObserver=Interceptor.attach(sourceFinalAddress,{
        onEnter(args){
          this.selected=false;
          try{if(!args[0].equals(pruner))return;const name=legendPrunerString(args[1]);if(!legendPrunerRoute(name,0x137890))return;
            this.name=name;this.started=Date.now();this.thread=this.threadId;this.arguments=Array.from({length:6},(_,i)=>ptr(args[i]));this.before=legendPrunerState(this.arguments);this.selected=true;legendPrunerCounts.observedSourceEntries++;
            send({event:'legend-pruner-source-final-enter',mode:'complete-source-final',name,thread:this.thread,caller:this.returnAddress.toString(),sourceFinal:sourceFinalAddress.toString(),arguments:this.arguments.map(p=>p.toString()),before:this.before,counts:legendPrunerSync()});
          }catch(e){legendPrunerCounts.errors++;send({event:'legend-pruner-read-error',stage:'source-final-enter',error:String(e)});}
        },
        onLeave(){if(!this.selected)return;try{legendPrunerCounts.observedSourceReturns++;send({event:'legend-pruner-source-return',mode:'complete-source-final',name:this.name,thread:this.thread,sourceReturnType:'void',sourcePruner:pruner.toString(),sourceFunction:sourceFinalAddress.toString(),arguments:this.arguments.map(p=>p.toString()),before:this.before,afterSource:legendPrunerState(this.arguments),elapsedMs:Date.now()-this.started,counts:legendPrunerSync()});}
          catch(e){legendPrunerCounts.errors++;send({event:'legend-pruner-read-error',stage:'source-final-return',error:String(e)});}}
      });
      // Source APIs resolve first. Module notification only schedules installation;
      // the deferred installer retains the existing exact target copy with NOLOAD.
      // BEGIN one guarded target vtable data-slot installation (no target code patch).
      function attachTarget(target){
        if(legendPrunerStopped||legendPrunerHook||target.path!=='/odm/lib64/libmialgoengine_custom.so')return;
        const finalAddress=legendPrunerGuard(target,LEGEND_PRUNER_TARGET_ID,0x5ba0c,'3f2303d5ff0302d1fd7b03a9f92300f9');
        legendPrunerGuard(engine,LEGEND_PRUNER_ENGINE_ID,0x13786c,'3b0340f9761b40f9e1430a91e2430791');
        legendPrunerGuard(target,LEGEND_PRUNER_TARGET_ID,0x61eb8,'080000f0087942f9600600f908410091');
        if(!target.base.add(legendPrunerVtableSpec.vtableGot).readPointer().equals(target.base.add(legendPrunerVtableSpec.vtable)))throw new Error('Target pruner factory vtable interposition');
        const slot=target.base.add(legendPrunerVtableSpec.slot),pageSize=Process.pageSize;
        if(!Number.isSafeInteger(pageSize)||pageSize<4096||pageSize>65536||(pageSize&(pageSize-1))!==0)throw new Error('Final slot page size');
        if(!slot.and(ptr(7)).isNull())throw new Error('Final slot alignment');
        const page=slot.and(ptr(pageSize-1).not()),range=Process.findRangeByAddress(slot);
        if(!range||!range.protection.includes('r')||range.protection.includes('x')||page.compare(range.base)<0||
            page.add(pageSize).compare(range.base.add(range.size))>0||slot.add(8).compare(range.base.add(range.size))>0)
          throw new Error('Final vtable slot readable data page');
        const owner=Process.findModuleByAddress(slot),functionOwner=Process.findModuleByAddress(finalAddress),code=Process.findRangeByAddress(finalAddress);
        if(!owner||!owner.base.equals(target.base)||owner.path!==target.path||!functionOwner||!functionOwner.base.equals(target.base)||
            functionOwner.path!==target.path||!code||!code.protection.includes('r')||!code.protection.includes('x')||
            finalAddress.add(16).compare(code.base.add(code.size))>0||!slot.readPointer().equals(finalAddress))
          throw new Error('Exact Final slot/function owner');
        // RTLD_NOW|RTLD_NOLOAD: retain this exact already-loaded target module; never introduce another copy.
        // BEGIN caller-bound NOLOAD: exact target Final anchors its own linker namespace.
        const callerLoader=Module.findGlobalExportByName('__loader_dlopen');
        if(callerLoader===null)throw new Error('No original caller-bound loader');
        const platformDl=legendPrunerModule('/apex/com.android.runtime/lib64/bionic/libdl.so','43bc85b43a74828fb4551ddc0b85d870');
        const platformDlopen=platformDl.getExportByName('dlopen');
        if(!platformDl||!legendPrunerGuard(platformDl,'43bc85b43a74828fb4551ddc0b85d870',0x401c,'3f2303d5fd7bbfa9fd030091ff2003d5').equals(platformDlopen))
          throw new Error('Original platform dlopen owner/ABI');
        legendPrunerGuard(platformDl,'43bc85b43a74828fb4551ddc0b85d870',0x402c,'e2031eaaa2000094fd7bc1a8bf2303d5');
        if(!platformDl.base.add(0x8140).readPointer().equals(callerLoader))throw new Error('Original platform caller loader GOT');
        const callerLoad=new NativeFunction(callerLoader,'pointer',['pointer','int','pointer']);
        const targetHandle=callerLoad(legendPrunerText(target.path),6,finalAddress);
        // END caller-bound NOLOAD: exact target Final anchors its own linker namespace.
        if(targetHandle.isNull())throw new Error('Target NOLOAD native lifetime pin: '+lastError());
        legendPrunerHandles.push({file:'target-custom-NOLOAD',handle:targetHandle});
        const dlsym=new NativeFunction(Module.getGlobalExportByName('dlsym'),'pointer',['pointer','pointer']);
        const resolvedFinal=dlsym(targetHandle,legendPrunerText('_ZN7mialgo223QcomPrunerCustomization14customizeFinalERKNSt3__112basic_stringIcNS1_11char_traitsIcEENS1_9allocatorIcEEEENS1_10shared_ptrI10MiMetadataEERNS1_6vectorIS7_NS5_IS7_EEEERNS1_3mapIS7_NSD_INS_11throughPathENS5_ISI_EEEENS1_4lessIS7_EENS5_INS1_4pairIS8_SK_EEEEEERNSH_IS7_NS1_3setINS_11disablePortENSL_IST_EENS5_IST_EEEESM_NS5_INSN_IS8_SW_EEEEEE'));
        if(!resolvedFinal.equals(finalAddress))throw new Error('Target native handle resolves another Final copy');
        const pinned=legendPrunerModule(target.path,LEGEND_PRUNER_TARGET_ID);
        if(!pinned.base.equals(target.base)||!slot.readPointer().equals(finalAddress))throw new Error('Pinned target module/slot changed');
        legendPrunerRetained.push(target,pinned,slot,finalAddress,selectAddress,targetHandle,dlsym,resolvedFinal,callerLoad,platformDl,callerLoader);
        const state={slot,address:finalAddress,original:finalAddress,entry:selectAddress,targetPrepared:false,
          publicationAttempted:false,published:false,armed:false,protectionRestored:false,nativeHandle:targetHandle};
        legendPrunerHook=state; // Ownership is recorded before any slot write, including partial failures.
        try{legendPrunerPublishSlot(slot,finalAddress,selectAddress,setTarget,Memory.protect,page,pageSize,range.protection,state);}
        catch(e){legendPrunerDisable();throw e;}
        state.armed=true;
        send({event:'legend-pruner-target-armed',mode:'complete-source-final',targetPath:target.path,targetBuildId:LEGEND_PRUNER_TARGET_ID,
          targetFinal:finalAddress.toString(),targetVtableAddressPoint:target.base.add(legendPrunerVtableSpec.addressPoint).toString(),
          targetFinalSlot:slot.toString(),slotOffset:legendPrunerVtableSpec.methodOffset,nativeSelector:selectAddress.toString(),
          targetNativeHandle:targetHandle.toString(),targetHandleFinal:resolvedFinal.toString(),noLoadCallerBound:true,noLoadFlags:6,
          namespaceAnchor:{path:target.path,base:target.base.toString(),va:'0x5ba0c',address:finalAddress.toString()},targetOriginalIsDirect:true,targetCodePatched:false,protectionRestored:state.protectionRestored});
      }
      // END one guarded target vtable data-slot installation (no target code patch).
      const targetModules=Process.enumerateModules().filter(m=>m.path==='/odm/lib64/libmialgoengine_custom.so');
      if(targetModules.length>1)throw new Error('Duplicate exact target custom path');
      if(targetModules.length===1)attachTarget(targetModules[0]);
      else legendPrunerWatcher=Process.attachModuleObserver({onAdded(m){
        if(m.path!=='/odm/lib64/libmialgoengine_custom.so')return;
        setTimeout(()=>{
          if(legendPrunerStopped||legendPrunerHook)return;
          try{attachTarget(legendPrunerModule('/odm/lib64/libmialgoengine_custom.so',LEGEND_PRUNER_TARGET_ID));}
          catch(e){legendPrunerCounts.errors++;send({event:'legend-pruner-target-arm-error',error:String(e)});}
        },100);
      }});
      legendPrunerLoaded=true;
      const result={event:'legend-pruner-loaded',pid:Process.id,namespace:namespace.toString(),sourcePath:source.path,sourceBuildId:LEGEND_PRUNER_SOURCE_ID,
        sourceSha256:'515972608e35302dc12bddbe99d9e4b2831b73c957ef1e8c063ad516f27dd500',targetPath:'/odm/lib64/libmialgoengine_custom.so',targetArmed:legendPrunerHook!==null&&legendPrunerHook.armed===true,targetInstallFailed:legendPrunerHook!==null&&legendPrunerHook.armed!==true,waitingForTarget:legendPrunerHook===null,
        expectedCallerReturn:engine.base.add(0x137890).toString(),sourceManager:manager.toString(),sourcePruner:pruner.toString(),sourceLegend:legendAddress.toString(),sourceFinal:sourceFinalAddress.toString(),sourceFinalCallees,
        selectorPath:selector.path,selectorBuildId:LEGEND_FINAL_SELECTOR_ID,selectorSha256:LEGEND_FINAL_SELECTOR_SHA,
        exactPipelines:['legendsnapshot','legendmonopansnapshot'],usesCompleteSourceFinalForLegend:true,preservesTargetFinalForOtherPipelines:true,appendsNoRules:true,requiresProviderRestartBeforeScriptUnload:true};
      send(result);return result;
    },
    snapshot(){return {loaded:legendPrunerLoaded,stopped:legendPrunerStopped,targetArmed:legendPrunerHook!==null&&legendPrunerHook.armed===true,targetInstallFailed:legendPrunerHook!==null&&legendPrunerHook.armed!==true,counts:legendPrunerSync(),residentHandles:legendPrunerHandles.map(h=>h.file)};},
    // BEGIN provider-restart ownership stop: no uncertain module reads or code/data restoration.
    stop(){
      legendPrunerStopped=true;if(legendPrunerWatcher){legendPrunerWatcher.detach();legendPrunerWatcher=null;}
      const activeAtDisable=legendPrunerDisable?legendPrunerDisable().toString():null;
      return {loaded:legendPrunerLoaded,stopped:true,activeAtDisable,routingDisabled:legendPrunerDisable!==null,
        counts:legendPrunerSync(),countsOwner:'pinned-native-selector',targetCodePatched:false,slotPublished:legendPrunerHook!==null&&legendPrunerHook.published,
        slotPublicationAttempted:legendPrunerHook!==null&&legendPrunerHook.publicationAttempted,
        targetSlotRestored:false,sourceObserverRetained:legendPrunerSourceObserver!==null,fullyDetached:false,
        retainedNativeHandles:legendPrunerHandles.length,residentHandles:legendPrunerHandles.map(h=>h.file),
        requiresProviderRestartBeforeScriptUnload:legendPrunerHandles.length>0,imageQualityAccepted:false,
        stopNativeReadsOnlyPinnedSelectorCounters:true,stopTargetReads:false,stopTargetWrites:false,stopListenerDetachRequested:0};
    }
    // END provider-restart ownership stop: no uncertain module reads or code/data restoration.
  };
  send({event:'legend-pruner-ready',loadsNothingUntilRpcLoad:true,ruleCheck:legendPrunerRuleCheck()});
}

trialStops.push(["legend_pruner_vtable_caller_trial.js",rpc.exports.stop]);trialLoads.push(rpc.exports.load);})();
(()=>{
'use strict';
// No hooks: the existing M9 namespace entry observers call this bounded reader.
function dipsPlaneShape(s){
 const {format,width,height,stride,sliceHeight,planes}=s;
 if(![17,35].includes(format)||![width,height,stride,sliceHeight,planes].every(Number.isSafeInteger)||
    width<2||height<2||width>8192||height>8192||width%2||height%2||planes!==2||
    stride<width||stride>32768||sliceHeight<height||sliceHeight>16384)throw new Error('Unsupported/bounded 8-bit semiplanar layout');
 return s;
}
function dipsPlaneGrid(n){const count=Math.min(n,32);return Array.from({length:count},(_,i)=>Math.floor((i+0.5)*n/count));}
function dipsPlaneStats(values){
 if(!values.length||values.length>1024)throw new Error('Plane sample bound');
 const histogram=Array(256).fill(0);let sum=0,squared=0;
 for(const v of values){if(!Number.isInteger(v)||v<0||v>255)throw new Error('Plane byte');histogram[v]++;sum+=v;squared+=v*v;}
 const q=p=>{const rank=Math.floor((values.length-1)*p);let count=0;for(let i=0;i<256;i++){count+=histogram[i];if(count>rank)return i;}};
 const mean=sum/values.length;return {samples:values.length,min:q(0),p01:q(.01),p50:q(.5),p99:q(.99),max:q(1),mean,std:Math.sqrt(Math.max(0,squared/values.length-mean*mean))};
}
if(typeof Process==='undefined'){
 const assert=require('assert'),shape={format:35,width:4096,height:3072,stride:4096,sliceHeight:3072,planes:2};
 assert.strictEqual(dipsPlaneShape(shape),shape);
 for(const delta of [{format:54},{width:4095},{height:3073},{stride:4095},{sliceHeight:3071},{planes:1},{height:NaN}])assert.throws(()=>dipsPlaneShape({...shape,...delta}));
 assert.strictEqual(dipsPlaneGrid(4096).length*dipsPlaneGrid(3072).length,1024);
 assert.deepStrictEqual(dipsPlaneGrid(2),[0,1]);assert.strictEqual(dipsPlaneStats([128,128]).std,0);
 const ramp=dipsPlaneStats(Array.from({length:256},(_,i)=>i));assert.strictEqual(ramp.mean,127.5);assert.strictEqual(ramp.p99,252);
 console.log(JSON.stringify({passed:true,shapeCases:8,maximumSamplesPerComponent:1024,installsHooks:false}));
}else{
 if(globalThis.nezha28DipsPlaneObserver)throw new Error('Duplicate DIPS sampler');
 const frames=new Map(),initializations=new Map();let stopped=false,v1Calls=0,runCalls=0,completed=0,errors=0;
 function readable(p,n){
  const address=ptr('0x'+(BigInt(p.toString())&0x00ffffffffffffffn).toString(16)),range=Process.findRangeByAddress(address);
  if(p.isNull()||!Number.isSafeInteger(n)||n<1||!range||!range.protection.includes('r')||address.add(n).compare(range.base.add(range.size))>0)throw new Error('Unreadable plane/header extent');
 }
 function image(p){
  readable(p,0x110);
  return {header:p.toString(),format:p.readU32(),width:p.add(4).readU32(),height:p.add(8).readU32(),
   stride:p.add(0x38).readU32(),sliceHeight:p.add(0x3c).readU32(),planes:p.add(0x70).readU32(),
   fd0:p.add(0x74).readS32(),fd1:p.add(0x78).readS32(),plane0:p.add(0x80).readPointer().toString(),plane1:p.add(0x88).readPointer().toString()};
 }
 function firstImage(request,offset){
  const map=request.add(offset);readable(map,24);
  const count=Number(map.add(16).readU64()),node=map.readPointer(),root=map.add(8).readPointer();
  if(!Number.isSafeInteger(count)||count<1||count>8||node.equals(map.add(8))||root.isNull())throw new Error('Request port map bound');
  readable(root,24);if(!root.add(16).readPointer().equals(map.add(8)))throw new Error('Request map sentinel');
  readable(node,0x40);const begin=node.add(0x28).readPointer(),end=node.add(0x30).readPointer(),length=Number(end.sub(begin).toString());
  if(begin.isNull()||!Number.isSafeInteger(length)||length<0x110||length>0x110*64||length%0x110)throw new Error('ImageParams vector bound');
  return {portCount:count,images:length/0x110,...image(begin)};
 }
 function planes(s){
  dipsPlaneShape(s);const y=ptr(s.plane0),uv=ptr(s.plane1);
  readable(y,(s.height-1)*s.stride+s.width);readable(uv,(s.height/2-1)*s.stride+s.width);
  const ys=[],a=[],b=[],xs=dipsPlaneGrid(s.width),uvxs=dipsPlaneGrid(s.width/2);let highBoth=0;
  for(const row of dipsPlaneGrid(s.height)){const bytes=new Uint8Array(y.add(row*s.stride).readByteArray(s.width));for(const col of xs)ys.push(bytes[col]);}
  for(const row of dipsPlaneGrid(s.height/2)){const bytes=new Uint8Array(uv.add(row*s.stride).readByteArray(s.width));for(const col of uvxs){const x=bytes[2*col],z=bytes[2*col+1];a.push(x);b.push(z);if(x>200&&z>200)highBoth++;}}
  return {Y:dipsPlaneStats(ys),chromaByte0:dipsPlaneStats(a),chromaByte1:dipsPlaneStats(b),bothChromaBytesAbove200Fraction:highBoth/a.length,
   chromaOrder:s.format===17?'format17 nominal VU':'format35 byte order unclassified',maximumSamplesPerComponent:1024};
 }
 function runParams(p){readable(p,0x48);return {inputY:p.readPointer().toString(),inputUV:p.add(8).readPointer().toString(),
  inputFd0:p.add(0x10).readS32(),inputFd1:p.add(0x14).readS32(),outputY:p.add(0x18).readPointer().toString(),outputUV:p.add(0x20).readPointer().toString(),
  outputFd0:p.add(0x28).readS32(),outputFd1:p.add(0x2c).readS32(),word38:p.add(0x38).readU32(),word3c:p.add(0x3c).readU32(),word40:p.add(0x40).readU32()};}
 function fail(stage,e){errors++;send({event:'dips-plane-error',stage,error:String(e)});}
 function enter(label,args,thread){
  if(stopped)return null;
  try{
   if(label==='legendST-process-v1'){
    if(v1Calls>=2)return null;const call=++v1Calls,request=args[1];readable(request,0x48);
    const frame={call,thread,request:request.toString(),requestWord48:null,input:firstImage(request,0),output:firstImage(request,0x18)};
    readable(request.add(0x48),4);frame.requestWord48=request.add(0x48).readU32();
    if(frames.has(thread))throw new Error('Nested source V1 call');frames.set(thread,frame);
    send({event:'dips-plane-v1-header',...frame});return {kind:'v1',thread,frame};
   }
   if(label==='DIPS-Init'){
    if(!frames.has(thread))return null;const p=args[1];readable(p,0x28);
    const state={kind:'init',key:args[0].toString(),height:p.add(4).readU32(),width:p.add(8).readU32(),stride:p.add(0xc).readU32(),word0:p.readU32(),trigger:p.add(0x10).readU32()};
    send({event:'dips-plane-init-header',thread,...state});return state;
   }
   if(label==='DIPS-Run'){
    const frame=frames.get(thread),init=initializations.get(args[0].toString());if(!frame||runCalls>=2)return null;
    if(!init)throw new Error('No successful same-handle Init');const params=runParams(args[1]);
    for(const image of [frame.input,frame.output]){dipsPlaneShape(image);if(image.width!==init.width||image.height!==init.height||image.stride!==init.stride)throw new Error('Init/ImageParams shape mismatch');}
    if(params.inputY!==frame.input.plane0||params.inputUV!==frame.input.plane1||params.outputY!==frame.output.plane0||params.outputUV!==frame.output.plane1||
       params.inputFd0!==frame.input.fd0||params.inputFd1!==frame.input.fd1||params.outputFd0!==frame.output.fd0||params.outputFd1!==frame.output.fd1)throw new Error('Run/ImageParams plane or FD mismatch');
    const state={kind:'run',call:++runCalls,thread,frame,init,params,paramsPointer:args[1].toString(),input:planes(frame.input)};
    send({event:'dips-plane-before',call:state.call,thread,request:frame.request,requestWord48:frame.requestWord48,init,params,input:state.input});return state;
   }
  }catch(e){fail('enter-'+label,e);}return null;
 }
 function leave(label,state,status){
  if(!state)return;
  try{
   if(state.kind==='init'){if(status===0)initializations.set(state.key,state);return;}
   if(state.kind==='v1'){if(frames.get(state.thread)===state.frame)frames.delete(state.thread);return;}
   if(state.kind==='run'){
    if(status!==0){send({event:'dips-plane-run-failed',call:state.call,thread:state.thread,status});return;}
    const params=runParams(ptr(state.paramsPointer));if(JSON.stringify(params)!==JSON.stringify(state.params))throw new Error('Run params changed');
    const output=planes(state.frame.output);completed++;send({event:'dips-plane-after',call:state.call,thread:state.thread,request:state.frame.request,
     requestWord48:state.frame.requestWord48,status,input:state.input,output,deltaYMean:output.Y.mean-state.input.Y.mean});
   }
  }catch(e){fail('leave-'+label,e);}
 }
 function snapshot(){return {readOnly:true,installsHooks:false,v1Calls,runCalls,completed,errors,pendingFrames:frames.size,initializations:initializations.size,maximumCalls:2,maximumSamplesPerComponent:1024,stopped};}
 globalThis.nezha28DipsPlaneObserver={enter,leave,snapshot};
 send({event:'dips-plane-ready',readOnly:true,installsHooks:false,maximumCalls:2,maximumSamplesPerComponent:1024,usesExistingM9EntryHooks:true});
 rpc.exports={stop(){stopped=true;frames.clear();initializations.clear();return snapshot();}};
}

trialStops.push(["observe_dips_planes_trial.js",rpc.exports.stop]);})();
(()=>{
'use strict';
// Explicit rpc.load/register only. No ModuleObserver or JS native-loader replacement.
const M9_ROOT='/data/vendor/camera/leica-moment-nezha28/m9-runtime';
const HELPER_ORIGINAL='/odm/lib64/libmetadataHelper.so';
const HELPER_PATH_HEX='2f6f646d2f6c696236342f6c69626d6574616461746148656c7065722e736f00';
const PLUGIN_ORIGINAL='/odm/lib64/camera/plugins/com.xiaomi.plugin.legendST.so';
const SHIM_ID='b7674f701f631626149b952aa56f82d23e4b1658';
const SHIM_SHA256='8a41d498129374c83d116e9ca2dd875163d30786a932e095719d30e2becfedd8';
const QNN=[['libQnnHtp.so','044fa30a8c20befb','QnnInterface_getProviders'],
  ['libQnnSystem.so','ccf07da702264f01','QnnSystemInterface_getProviders'],
  ['libQnnHtpV81Stub.so','28c6bd2fd3fb1082','stubLoadTransportFuncs']];
const HELPER_CALLS=[{call:0xc2a4,returned:0xc2a8,bl:0x940004c7,flagsAt:0xc294},
  {call:0xaed8,returned:0xaedc,bl:0x940009ba,flagsAt:0xaed4}];
function redirectHelper(path,relativeReturn,flags){return path===HELPER_ORIGINAL&&flags===0x102&&HELPER_CALLS.some(site=>site.returned===relativeReturn);}
function helperPathBytes(value){return value===HELPER_PATH_HEX;}
function redirectPlugin(path,relativeReturn){return path===PLUGIN_ORIGINAL&&relativeReturn===0x28180;}
function ruleCheck(){
  for(const site of HELPER_CALLS)if(!redirectHelper(HELPER_ORIGINAL,site.returned,0x102))throw new Error('Original helper caller');
  for(const pair of [[HELPER_ORIGINAL,0xaee0,0x102],[HELPER_ORIGINAL,0xc2ac,0x102],
      ['/vendor/lib64/libmetadataHelper.so',0xaedc,0x102],['/odm/lib64/libmicamera_adapter.so',0xc2a8,0x102],
      [HELPER_ORIGINAL,0xc2a8,2],[HELPER_ORIGINAL,0xaedc,0x100],[HELPER_ORIGINAL+'.extra',0xc2a8,0x102]])
    if(redirectHelper(...pair))throw new Error('Redirect scope');
  if(!redirectPlugin(PLUGIN_ORIGINAL,0x28180))throw new Error('Original plugin caller');
  for(const pair of [[PLUGIN_ORIGINAL,0x28184],[PLUGIN_ORIGINAL+'.extra',0x28180],['/odm/lib64/camera/plugins/com.xiaomi.plugin.filmnoise.so',0x28180]])
    if(redirectPlugin(...pair))throw new Error('Plugin redirect scope');
  if(!helperPathBytes(HELPER_PATH_HEX))throw new Error('Exact helper bytes');
  for(const wrong of [HELPER_PATH_HEX.slice(0,-2)+'01','00'+HELPER_PATH_HEX.slice(2),HELPER_PATH_HEX+'00'])
    if(helperPathBytes(wrong))throw new Error('Exact helper NUL/bytes bound');
  return {passed:true,cases:17};
}
if(typeof Process==='undefined')console.log(JSON.stringify(ruleCheck()));
else{
  ruleCheck();
  const retained=[],handles=[],observations=[],counts={};
  let loaded=false,stopped=false,errors=0,loaderState=null,bridge=null;
  function ctext(s){const p=Memory.allocUtf8String(s);retained.push(p);return p;}
  function hex(p,n){return Array.from(new Uint8Array(p.readByteArray(n)),b=>b.toString(16).padStart(2,'0')).join('');}
  function buildId(module){
    const b=module.base;
    if(b.readU32()!==0x464c457f||b.add(4).readU8()!==2||b.add(5).readU8()!==1)throw new Error('ELF64 LE');
    const off=Number(b.add(32).readU64()),size=b.add(54).readU16(),count=b.add(56).readU16();
    if(off>4096||size!==56||count>32)throw new Error('ELF headers bound');
    for(let i=0;i<count;i++){
      const ph=b.add(off+i*size);if(ph.readU32()!==4)continue;
      const va=Number(ph.add(16).readU64()),n=Number(ph.add(40).readU64());if(n>4096)throw new Error('ELF note bound');
      for(let j=0;j+12<=n;){
        const p=b.add(va+j),a=p.readU32(),d=p.add(4).readU32(),t=p.add(8).readU32(),next=12+((a+3)&~3)+((d+3)&~3);
        if(next<12||next>n-j)throw new Error('Malformed note');
        if(t===3&&a===4&&p.add(12).readU32()===0x00554e47&&d>=8&&d<=32)return hex(p.add(16),d);
        j+=next;
      }
    }
    throw new Error('Build ID absent '+module.path);
  }
  function guard(module,id,va,bytes){
    if(buildId(module)!==id||hex(module.base.add(va),16)!==bytes)throw new Error('Exact ELF/entry guard '+module.path+' '+va.toString(16));
    return module.base.add(va);
  }
  function exactModule(path,id){
    const found=Process.enumerateModules().filter(m=>m.path===path);
    if(found.length!==1||buildId(found[0])!==id)throw new Error('Private module path/identity '+path);
    return found[0];
  }
  function globalQnn(){return Process.enumerateModules().filter(m=>m.name.startsWith('libQnn')&&!m.path.startsWith(M9_ROOT+'/'))
    .map(m=>({path:m.path,base:m.base.toString(),id:buildId(m)}));}
  function helperIdentity(plugin,helper,metatag){
    const rows=[],risks=[];
    function owner(address){const m=Process.findModuleByAddress(address);return m?{path:m.path,base:m.base.toString(),va:address.sub(m.base).toString()}:null;}
    function check(module,va,expectedModule,expectedVa,label){
      const address=module.base.add(va),actual=address.readPointer(),expected=expectedModule.base.add(expectedVa),matches=actual.equals(expected);
      rows.push({label,address:address.toString(),actual:actual.toString(),owner:owner(actual),expected:expected.toString(),matches});
      if(!matches)risks.push(label);
    }
    check(plugin,0x10b48,plugin,0x14198,'ST client guard GOT');
    check(plugin,0x10b50,plugin,0x14180,'ST client GOT');
    for(const [va,target,label] of [[0x48ff8,0x48758,'Qcom vtable GOT'],[0x49000,0x48cc8,'manager vtable GOT'],
        [0x49008,0x4535c,'manager destructor GOT'],[0x49010,0x48cf8,'helper owner vtable GOT'],
        [0x49158,0x45340,'manager constructor GOT'],[0x49048,0x183d0,'GetMetaData GOT'],
        [0x48790,0x1a344,'GetAndroidJpegOrientation slot'],[0x48a28,0x277dc,'GetRealCCT slot'],
        [0x48a30,0x2a73c,'GetImgName slot'],[0x48ae0,0x3be10,'GetAECFrameControl slot'],
        [0x48ce8,0x453f8,'manager Init slot'],[0x48cf0,0x45404,'manager GetMetadataHelper slot']])
      check(helper,va,helper,target,label);
    if(!metatag||metatag.path!==M9_ROOT+'/lib/libmetatagwrapper.so'||buildId(metatag)!=='1e4324525c32df80ae4613d9f2a0210d')
      risks.push('source MetaTagWrapper identity');
    if(metatag){
      check(helper,0x49078,metatag,0x8448,'source MetaTagWrapper getInstance GOT');
      check(helper,0x49080,metatag,0x8a10,'source MetaTagWrapper lookup GOT');
    }
    const client=plugin.base.add(0x14180),manager=client.add(8).readPointer(),active=client.add(16).readS32();
    const state={address:client.toString(),guard:plugin.base.add(0x14198).readU64().toString(),
      handle:client.readPointer().toString(),manager:manager.toString(),managerOwner:owner(manager),active};
    if(active!==0){
      if(active!==1||!manager.equals(helper.base.add(0x4c468)))risks.push('ST client already uses another manager');
      else{
        check(helper,0x4c468,helper,0x48cd8,'live manager vptr');
        const object=manager.add(8).readPointer();state.helperObject=object.toString();
        if(!object.isNull()){
          const vptr=object.readPointer();state.helperVptr=vptr.toString();state.helperVptrOwner=owner(vptr);
          if(!vptr.equals(helper.base.add(0x48768)))risks.push('live helper vptr');
        }
      }
    }
    return {event:'m9-source-helper-identity',passed:risks.length===0,risks,rows,sourceClient:state,readonly:true};
  }
  function string(p){
    if(p.isNull())throw new Error('Null string');
    const first=p.readU8(),long=(first&1)!==0,n=long?Number(p.add(8).readU64()):first>>>1;
    if(!Number.isInteger(n)||n<0||n>192)throw new Error('Bounded factory string');
    return n===0?'':(long?p.add(16).readPointer():p.add(1)).readUtf8String(n);
  }
  function swapGot(address,expected,replacement){
    const range=Process.findRangeByAddress(address);
    if(!range||range.protection.includes('x')||address.add(8).compare(range.base.add(range.size))>0||
        address.toUInt32()%8!==0||!address.readPointer().equals(expected))throw new Error('Exact GOT pointer/range guard');
    const page=address.sub(address.toUInt32()%Process.pageSize),protection=range.protection;
    if(!Memory.protect(page,Process.pageSize,'rw-'))throw new Error('GOT temporary RW denied');
    try{
      if(!address.readPointer().equals(expected))throw new Error('GOT changed before write');
      address.writePointer(replacement);
    }finally{if(!Memory.protect(page,Process.pageSize,protection))throw new Error('GOT original protection restore failed');}
    if(!address.readPointer().equals(replacement))throw new Error('GOT write did not persist');
    return {page:page.toString(),originalProtection:protection,restoredProtection:Process.findRangeByAddress(address).protection};
  }
  function bridgeStats(){
    if(!bridge)return null;
    const labels=['total','privateAttempts','privateSuccess','privateFailure','forwarded','active'];
    const read=offset=>Object.fromEntries(labels.map((name,i)=>[name,bridge.stats.add((i+offset)*8).readU64().toString()]));
    return {...read(0),helper:read(6)};
  }
  function observe(module,id,label,va,bytes,argc){
    const address=guard(module,id,va,bytes);
    observations.push(Interceptor.attach(address,{
      onEnter(args){this.arguments=Array.from({length:argc},(_,i)=>args[i].toString());this.started=Date.now();
        this.caller=this.returnAddress.toString();counts[label+':enter']=(counts[label+':enter']||0)+1;
        send({event:'m9-original-enter',label,thread:this.threadId,caller:this.caller,arguments:this.arguments});
        this.planeObserver=globalThis.nezha28DipsPlaneObserver;
        if(this.planeObserver)this.planeState=this.planeObserver.enter(label,args,this.threadId);},
      onLeave(ret){const status=ret.toInt32();counts[label+':'+status]=(counts[label+':'+status]||0)+1;
        send({event:'m9-original-return',label,thread:this.threadId,caller:this.caller,status,rawReturn:ret.toString(),
          elapsedMs:Date.now()-this.started,arguments:this.arguments});
        if(this.planeObserver)this.planeObserver.leave(label,this.planeState,status);}
    }));
  }
  rpc.exports={
    load(mode='private'){
      if(stopped)throw new Error('Trial already stopped');
      if(loaded)throw new Error('Namespace already loaded; never register duplicate providers');
      if(mode!=='private'&&mode!=='shared')throw new Error('QNN mode must be private or shared');
      const engine=Process.getModuleByName('libmialgoengine.so');
      if(engine.path!=='/odm/lib64/libmialgoengine.so'||buildId(engine)!=='175e331d07f597f7defe6f351e59dc49')throw new Error('Current target engine identity');
      const before=globalQnn();
      // Resolve platform APIs here, outside every native loader/onAdded callback.
      const libdl=Module.load('libdl_android.so');
      const create=new NativeFunction(libdl.getExportByName('android_create_namespace'),'pointer',['pointer','pointer','pointer','uint64','pointer','pointer']);
      const link=new NativeFunction(libdl.getExportByName('android_link_namespaces'),'bool',['pointer','pointer','pointer']);
      const dlopenAddress=Module.getGlobalExportByName('dlopen');
      const load=new NativeFunction(Module.getGlobalExportByName('android_dlopen_ext'),'pointer',['pointer','int','pointer']);
      const symbol=new NativeFunction(Module.getGlobalExportByName('dlsym'),'pointer',['pointer','pointer']);
      const error=new NativeFunction(Module.getGlobalExportByName('dlerror'),'pointer',[]);
      function lastError(){const p=error();return p.isNull()?'no dlerror':p.readCString(2048);}
      const directory=M9_ROOT+'/lib';
      // Empty shared-mode search path prevents private QNN copies from shadowing the linked original runtime.
      const ns=create(ctext('nezha28_m9_original_trial'),ctext(mode==='shared'?'':directory),ctext(''),1,ctext(M9_ROOT),ptr(0));
      if(ns.isNull())throw new Error('Namespace: '+lastError());
      const shared=['libc.so','libm.so','libdl.so','liblog.so','libz.so','libcutils.so','libutils.so','libcamera_metadata.so',
        'libcom.xiaomi.pluginutils.so','libcom.xiaomi.metadatautils.so','libcom.xiaomi.debug.so','com.xiaomi.camdfx.so','libcamlog.so',
        'libcom.xiaomi.cam.miexifmgr.so','libcameraopt_stub.so','libc++.so','libOpenCL.so','libcdsprpc.so','libmicamera_adapter.so'];
      if(mode==='shared')shared.push(...QNN.map(row=>row[0]));
      if(!link(ns,ptr(0),ctext(shared.join(':'))))throw new Error('Namespace link: '+lastError());
      const ext=Memory.alloc(48);retained.push(ext);ext.writeByteArray(new Uint8Array(48));ext.writeU64(0x200);ext.add(40).writePointer(ns);
      const qnnOrigins=[];
      for(const [file,id,entry] of QNN){
        const path=mode==='shared'?file:directory+'/'+file,handle=load(ctext(path),2,ext);
        if(handle.isNull())throw new Error('QNN '+mode+' load '+file+': '+lastError());
        handles.push({file,handle});
        const expectedPath=(mode==='shared'?'/odm/lib64':directory)+'/'+file,module=exactModule(expectedPath,id);
        const address=symbol(handle,ctext(entry));
        if(address.isNull()||!Process.findModuleByAddress(address)?.base.equals(module.base))throw new Error('Actual QNN handle origin '+file);
        qnnOrigins.push({file,path:module.path,base:module.base.toString(),id,entry,entryAddress:address.toString()});
      }
      const privateFiles=mode==='shared'?['libc++_shared.so','libmialgo_utils.so','libLMSceneSeg.so',
        'libmetatagwrapper.so','libmetadataHelper.so','libmialgo_styletrans.so','com.xiaomi.plugin.legendST.so']:
        ['libmetadataHelper.so','com.xiaomi.plugin.legendST.so'];
      for(const file of privateFiles){
        const handle=load(ctext(directory+'/'+file),2,ext);
        if(handle.isNull())throw new Error('Private load '+file+': '+lastError());
        handles.push({file,handle});
      }
      const pluginId='610bba80296baa57f128bbc721436157',styleId='f785fa644b7e5d83b1d047efa44b742743b34934';
      const plugin=exactModule(directory+'/com.xiaomi.plugin.legendST.so',pluginId);
      const helper=exactModule(directory+'/libmetadataHelper.so','f104c12664f3260b6238fe1901654a59');
      // The customizer namespace may also map the same original wrapper path; follow this helper's actual import.
      const metatag=Process.findModuleByAddress(helper.base.add(0x49078).readPointer());
      const style=exactModule(directory+'/libmialgo_styletrans.so',styleId);
      const connect=guard(plugin,pluginId,0x8160,'3f2303d5fd7bbea9f30b00f9fd030091');
      const getInstance=guard(helper,'f104c12664f3260b6238fe1901654a59',0x45960,'3f2303d5fd7bbea9f30b00f9fd030091');
      for(const site of HELPER_CALLS)if(plugin.base.add(site.call).readU32()!==site.bl||plugin.base.add(site.flagsAt).readU32()!==0x52802041)
        throw new Error('Original absolute dlopen callsite/flags '+site.call.toString(16));
      const originalPathHex=hex(plugin.base.add(0x32df),HELPER_ORIGINAL.length+1);
      if(!helperPathBytes(originalPathHex))throw new Error('Original absolute helper path bytes '+originalPathHex);
      observe(plugin,pluginId,'legendST-initialize',0x8c00,'3f2303d5fd7bbea9f44f01a9fd030091',3);
      observe(plugin,pluginId,'legendST-process-v1',0x9288,'3f2303d5fd7bbaa9fc6f01a9fa6702a9',2);
      observe(style,styleId,'DIPS-Init',0x474358,'fd7bbaa9fc6f01a9fa6702a9f85f03a9',2);
      observe(style,styleId,'DIPS-Run',0x4751d4,'ff4306d1fd7b14a9fcab00f9f85f16a9',2);
      observe(style,styleId,'DIPS-Unit',0x474e94,'ff4305d1fd7b11a9fc5f12a9f65713a9',1);
      const after=globalQnn();
      if(mode==='private'&&JSON.stringify(before)!==JSON.stringify(after))throw new Error('Default QNN identity changed');
      if(mode==='shared'){
        for(const prior of before)if(!after.some(item=>JSON.stringify(item)===JSON.stringify(prior)))throw new Error('Existing default QNN changed');
        for(const item of after)if(!before.some(prior=>JSON.stringify(item)===JSON.stringify(prior))&&
            !qnnOrigins.some(origin=>origin.path===item.path&&origin.base===item.base&&origin.id===item.id))throw new Error('Unrelated default QNN added');
        if(Process.enumerateModules().some(module=>QNN.some(row=>row[0]===module.name)&&module.path.startsWith(M9_ROOT+'/')))
          throw new Error('Private QNN shadowed shared runtime');
      }
      const helperBindings=helperIdentity(plugin,helper,metatag);send(helperBindings);
      loaded=true;
      loaderState={engine,plugin,pluginId,helper,metatag,connect,ext,load,dlopenAddress,directory,mode};globalThis.armRawMetadataHelper(ext,directory,dlopenAddress);
      const result={event:'m9-namespace-loaded',pid:Process.id,namespace:ns.toString(),privateRoot:M9_ROOT,
        pluginBase:plugin.base.toString(),miviconnect:connect.toString(),sourceHelperGetInstance:getInstance.toString(),
        handle:handles.find(h=>h.file===plugin.name).handle.toString(),qnnMode:mode,qnnOrigins,globalQnnBefore:before,globalQnnAfter:after,
        helperBindings,registered:false,graphTested:false,dipsExecuted:false,requiresProviderRestartBeforeScriptUnload:true};
      send(result);return result;
    },
    register(){
      if(stopped||!loaded||bridge)throw new Error('Load once before arming factory once');
      const s=loaderState,utils=Process.getModuleByName('libcom.xiaomi.pluginutils.so');
      const helperBindings=helperIdentity(s.plugin,s.helper,s.metatag);send(helperBindings);
      if(!helperBindings.passed)throw new Error('Source helper identity rejected: '+helperBindings.risks.join(', '));
      if(utils.path!=='/odm/lib64/libcom.xiaomi.pluginutils.so')throw new Error('Target pluginutils path');
      const utilsId='38901992031c2fd9a124c8ea8c6a9853';
      const originalDLibrary=guard(utils,utilsId,0x28138,'3f2303d5fd7bbca9f70b00f9f65702a9');
      const confirm=guard(utils,utilsId,0x2c860,'3f2303d5ff8302d1fd7b04a9fc6f05a9');
      const getProvider=guard(s.engine,'175e331d07f597f7defe6f351e59dc49',0x1b3ef0,'3f2303d5ff4303d1fd7b07a9fc6f08a9');
      if(utils.base.add(0x2817c).readU32()!==0x94017405)throw new Error('Original DLibrary dlopen BL');
      const got=utils.base.add(0x89418),original=got.readPointer();
      if(!original.equals(s.dlopenAddress))throw new Error('Original dlopen GOT identity');
      const helperGot=s.plugin.base.add(0x10d20),helperOriginal=helperGot.readPointer();
      if(!helperOriginal.equals(s.dlopenAddress))throw new Error('Original source ST dlopen GOT identity');
      // Resolve every platform helper before the shim is reachable from native loader callers.
      const callerLoader=Module.findGlobalExportByName('__loader_dlopen');
      if(callerLoader===null)throw new Error('No __loader_dlopen; refuse namespace-losing fallback');
      const namespaceLoader=Module.getGlobalExportByName('android_dlopen_ext');
      const shimPath=s.directory+'/libnezha28_m9_dlopen_shim.so';
      const handle=s.load(ctext(shimPath),2,s.ext);
      if(handle.isNull())throw new Error('Native GOT shim did not load');
      handles.push({file:'libnezha28_m9_dlopen_shim.so',handle});
      const shim=exactModule(shimPath,SHIM_ID);
      const configureAddress=guard(shim,SHIM_ID,0x4478,'e80300aa00008012880200b4610200b4');
      const entry=guard(shim,SHIM_ID,0x4520,'fd7bbea9f44f01a9ff2003d553000090');
      const helperEntry=guard(shim,SHIM_ID,0x4658,'fd7bbea9f30b00f9ff2003d553000090');
      const disableAddress=guard(shim,SHIM_ID,0x47b8,'4800009008a122911ffd9fc848000090');
      const statsAddress=guard(shim,SHIM_ID,0x47e0,'4000009000c02291c0035fd600000000');
      const configure=new NativeFunction(configureAddress,'int',['pointer','pointer','pointer','pointer','pointer','pointer']);
      const disable=new NativeFunction(disableAddress,'uint64',[]),readStats=new NativeFunction(statsAddress,'pointer',[]);
      const expectedReturn=utils.base.add(0x28180);
      const helperReturns=HELPER_CALLS.map(site=>s.plugin.base.add(site.returned));
      if(configure(expectedReturn,...helperReturns,s.ext,callerLoader,namespaceLoader)!==0)throw new Error('Native shim configure rejected');
      bridge={got,original,entry,helperGot,helperOriginal,helperEntry,disable,stats:readStats(),gotRestored:true,helperGotRestored:true};
      // Observe original source/target code only; registration, confirmation and provider selection remain native.
      observe(s.plugin,s.pluginId,'legendST-miviconnect',0x8160,'3f2303d5fd7bbea9f30b00f9fd030091',1);
      const factoryThreads=new Map();
      observations.push(Interceptor.attach(getProvider,{
        onEnter(args){
          this.selected=false;
          try{if(string(args[1])!=='com.xiaomi.plugin.legendST')return;
            this.selected=true;this.self=args[0];this.manager=args[0].add(0xa0);
            this.previous=factoryThreads.get(this.threadId);factoryThreads.set(this.threadId,this.manager.toString());
            counts['legendST-original-factory:enter']=(counts['legendST-original-factory:enter']||0)+1;
            send({event:'m9-original-factory-enter',self:this.self.toString(),pluginManager:this.self.add(0x88).toString(),providerManager:this.manager.toString()});
          }catch(e){errors++;send({event:'m9-factory-read-error',error:String(e)});}
        },
        onLeave(ret){if(!this.selected)return;
          try{const vptr=ret.isNull()?ptr(0):ret.readPointer(),sourceProvider=vptr.equals(s.plugin.base.add(0x10790));
            counts['legendST-original-provider:'+sourceProvider]=(counts['legendST-original-provider:'+sourceProvider]||0)+1;
            send({event:'m9-original-factory-return',provider:ret.toString(),vptr:vptr.toString(),expectedSourceVptr:s.plugin.base.add(0x10790).toString(),sourceProvider});
          }catch(e){errors++;send({event:'m9-provider-read-error',error:String(e)});}
          finally{if(this.previous===undefined)factoryThreads.delete(this.threadId);else factoryThreads.set(this.threadId,this.previous);}
        }
      }));
      observations.push(Interceptor.attach(confirm,{
        onEnter(args){this.selected=factoryThreads.get(this.threadId)===args[0].toString();this.manager=args[0];},
        onLeave(ret){if(!this.selected)return;const raw=ret.toInt32();counts['legendST-original-confirm:'+raw]=(counts['legendST-original-confirm:'+raw]||0)+1;
          send({event:'m9-original-confirm-return',providerManager:this.manager.toString(),rawReturn:raw});}
      }));
      observations.push(Interceptor.attach(originalDLibrary,{
        onEnter(args){this.selected=false;try{this.selected=string(args[0])===PLUGIN_ORIGINAL;}catch(_){}},
        onLeave(ret){if(!this.selected)return;try{send({event:'m9-original-dlibrary-return',wrapper:ret.toString(),handle:ret.isNull()?null:ret.readPointer().toString()});}
          catch(e){errors++;send({event:'m9-dlibrary-read-error',error:String(e)});}}
      }));
      const helperProtection=swapGot(helperGot,helperOriginal,helperEntry);
      bridge.helperGotRestored=false;
      const protection=swapGot(got,original,entry);
      bridge.gotRestored=false;
      const result={event:'m9-original-factory-armed',pid:Process.id,gotAddress:got.toString(),gotOriginal:original.toString(),gotReplacement:entry.toString(),
        expectedReturnAddress:expectedReturn.toString(),exactOriginalPath:PLUGIN_ORIGINAL,privatePluginPath:s.directory+'/com.xiaomi.plugin.legendST.so',
        helperGotAddress:helperGot.toString(),helperGotOriginal:helperOriginal.toString(),helperGotReplacement:helperEntry.toString(),
        exactHelperReturnAddresses:helperReturns.map(p=>p.toString()),exactHelperPath:HELPER_ORIGINAL,helperFlags:0x102,helperProtection,
        helperUsesExplicitSourceNamespace:true,globalDlopenJsHook:false,
        shimBuildId:SHIM_ID,shimSha256:SHIM_SHA256,protection,registered:false,registrationArmed:true,usesRealDLibraryCache:true,
        usesOriginalMiviconnectAndConfirm:true,requiresProviderRestartBeforeScriptUnload:true};
      send(result);return result;
    },
    snapshot(){return {loaded,stopped,errors,counts,bridge:bridgeStats(),gotRestored:bridge?bridge.gotRestored:null,
      helperGotRestored:bridge?bridge.helperGotRestored:null,
      helperBindings:loaderState?helperIdentity(loaderState.plugin,loaderState.helper,loaderState.metatag):null};},
    stop(){stopped=true;
      if(bridge)bridge.disable();
      if(bridge&&!bridge.gotRestored){swapGot(bridge.got,bridge.entry,bridge.original);bridge.gotRestored=true;}
      if(bridge&&!bridge.helperGotRestored){swapGot(bridge.helperGot,bridge.helperEntry,bridge.helperOriginal);bridge.helperGotRestored=true;}
      for(const h of observations)h.detach();observations.length=0;
      // The parent must restart provider before unloading code/namespace handles still held by camera objects.
      return {loaded,errors,counts,residentHandles:handles.map(h=>h.file),globalDlopenJsHook:false,
        bridge:bridgeStats(),gotRestored:bridge?bridge.gotRestored:null,helperGotRestored:bridge?bridge.helperGotRestored:null,
        requiresProviderRestartBeforeScriptUnload:handles.length>0,
        graphTested:false,imageQualityAccepted:false};}
  };
  send({event:'m9-namespace-trial-ready',loadsNothingUntilRpcLoad:true,ruleCheck:ruleCheck()});
}

trialStops.push(["nezha28_m9_namespace_load.js",rpc.exports.stop]);const m9Load=rpc.exports.load,m9Register=rpc.exports.register;trialLoads.push(()=>({load:m9Load("shared"),privateProvider:globalThis.isolatedFactoryRpc.addm9(),armed:m9Register()}));})();
(()=>{
'use strict';
// The source slot+0x10 wrapper moves a 0x90-byte MiaParams, including owner+0x88.
// The target caller owns only 0x88 bytes. Give the real wrapper an owned clone.
const engineSpec={name:'libmialgoengine.so',id:'175e331d07f597f7defe6f351e59dc49',
  stringCopy:0x9a5d0,stringHead:'3f2303d5fd7bbda9f65701a9f44f02a9',
  retain:0x1c9e30,retainHead:'5f2403d5900000f010427c3970000034',
  destroy:0x71170,destroyHead:'3f2303d5fd7bbea9f44f01a9fd030091',
  caller:0xe1c40,callerHead:'e0003fd6f6a340f9f303002a760100b4',returnOffset:0xe1c44};
const wrapperHead='3f2303d5ff4303d1fd7b0aa9f55b00f9';
const wrapperSize=0x1d0;
const pluginSpecs={
  'com.xiaomi.plugin.jpegrAggr.so':{"id": "53a18ba9a32915174d71b62e06d99180", "sha256": "fa63e66846bafbb32b756a71b3e6cc87cabf1fdfba9859f3c81345d41575ddc8", "wrapper": 167592, "hash": 2978392915, "path": "/data/vendor/camera/leica-moment-nezha28/raw-original-100/com.xiaomi.plugin.jpegrAggr.so"},
  'com.xiaomi.plugin.mialgoallinone.so':{"id": "d575eee6a1ea9bd83fb2ff5e3bc61f32", "sha256": "0ccb5e69345ff4428f99212ee366d27cf95c297696da8b069363888539d5939e", "wrapper": 289944, "hash": 138840511, "path": "/data/vendor/camera/leica-moment-nezha28/raw-original-100/com.xiaomi.plugin.mialgoallinone.so"},
  'com.xiaomi.plugin.asd.so':{"id": "8085dd2a77246b371f2c457983fb2fcc", "wrapper": 425604, "hash": 2254008616, "sha256": "f44f000df10b3dd881ea2cdf3b9f4a8fa49501d990babb110ea49574dda6e18c", "path": "/data/vendor/camera/leica-moment-nezha28/official-asd/lib/com.xiaomi.plugin.asd.so"},
  'com.xiaomi.plugin.offcamformatconvertor.so':{id:'50a4ba45bedc612fcfe1596d99e2dedd',wrapper:0x21028,hash:0xcdc11a33,sha256:'4088aa45c7dc1577f906964077e8bb1b54a0b0c4511745b31fc600bbd53d9ae0'},
  'com.xiaomi.plugin.offcammfnr.so':{id:'c2ad6a0b1e2026909ce3e89479173aec',wrapper:0x21034,hash:0x66e1783b,sha256:'0769fbaec523b86ea2994fae4837ce495c9a5d3df18d82ef45aca0cd43b2576a'},
  'com.xiaomi.plugin.offcamjpeg.so':{id:'1c206649e8724e9a99ab17e63ec59c4a',wrapper:0x1d028,hash:0x4fd9109c,sha256:'470b1048aa51b6d75041f4c4b7dcd24c9f441dfed8e133112beebfff98f4eed2'},
  'com.xiaomi.plugin.filmnoise.so':{id:'5c5b9f75f7d8c7de4fc0b06100e36211',wrapper:0x6568,hash:0x6d843ff8,sha256:'7363b8f61dab02fc38b190dbc127e97565306a79a5b5ad2b0009e226de33cc6b'},
  'com.xiaomi.plugin.mileicafilter.so':{id:'60ccc9ca97a4613ab439501e5c67698f',wrapper:0x11d10,hash:0xa05d66b6,sha256:'b98e4422ce7991d8ac55f2ec6eb88da0d08c1aad1752b90073819bb3ffe8c566'},
  'com.xiaomi.plugin.legendST.so':{id:'610bba80296baa57f128bbc721436157',wrapper:0xbabc,hash:0xebe90b6b,sha256:'5febdb53e695ee41dcd2f12a92fbb1f2bf17c31e2b78be1e812f8ae776782c15',path:'/data/vendor/camera/leica-moment-nezha28/m9-runtime/lib/com.xiaomi.plugin.legendST.so'}
};
function hashBytes(bytes){let h=0x811c9dc5;for(const b of bytes)h=Math.imul(h^b,0x1000193)>>>0;return h;}
function checkedStringLength(firstByte,longSize){
  const length=(firstByte&1)?longSize:firstByte>>>1;
  if(!Number.isSafeInteger(length)||length<0||length>4096||(!(firstByte&1)&&length>22))throw new Error('MiaParams string bounds');
  return length;
}
function ruleCheck(){
  const assert=x=>{if(!x)throw new Error('MiaParams ABI rule');};
  assert(hashBytes([])===0x811c9dc5&&hashBytes([97,98,99])===0x1a47e90b);
  assert(checkedStringLength(0,999)===0&&checkedStringLength(44,999)===22&&checkedStringLength(1,4096)===4096);
  for(const pair of [[46,0],[1,-1],[1,4097],[1,NaN]]){let rejected=false;try{checkedStringLength(...pair);}catch(_){rejected=true;}assert(rejected);}
  const original=new Uint8Array(0x88);original.fill(0xa5);
  const clone=new Uint8Array(0x90);clone.set(original);clone.fill(0,0x88);
  assert(clone[0x80]===0xa5&&clone[0x87]===0xa5&&clone[0x88]===0&&clone[0x8f]===0);
  clone.fill(0,0,0x38);clone.fill(0,0x80);
  assert(original.every(b=>b===0xa5));
  assert(Object.values(pluginSpecs).every(s=>s.id.length===32&&s.sha256.length===64&&s.wrapper%4===0));
  return {passed:true,cases:12};
}
if(typeof Process==='undefined')console.log(JSON.stringify(ruleCheck()));
else{
  ruleCheck();
  if(Process.arch!=='arm64'||Process.pointerSize!==8)throw new Error('arm64 ABI required');
  const hooks=[],installed=new Set();
  let engine=null,stringCopy=null,retain=null,destroy=null,active=0,errors=0,stopRequested=false,stopped=false;
  const counts={enter:0,bridged:0,returned:0,sourceCallerSkipped:0,unexpectedTargetCaller:0,privateNonNull:0,originalUnchanged:0,moved:0,notMoved:0};
  function bytes(p,n){return new Uint8Array(p.readByteArray(n));}
  function hex(p,n){return Array.from(bytes(p,n),b=>b.toString(16).padStart(2,'0')).join('');}
  function buildId(m){
    const b=m.base;if(b.readU32()!==0x464c457f||b.add(4).readU8()!==2||b.add(5).readU8()!==1)throw new Error('ELF identity');
    const off=Number(b.add(32).readU64()),size=b.add(54).readU16(),count=b.add(56).readU16();
    if(off>4096||size!==56||count>32)throw new Error('ELF headers bound');
    for(let i=0;i<count;i++){
      const ph=b.add(off+i*size);if(ph.readU32()!==4)continue;
      const va=Number(ph.add(16).readU64()),n=Number(ph.add(40).readU64());if(n>4096)throw new Error('ELF notes bound');
      for(let j=0;j+12<=n;){
        const p=b.add(va+j),a=p.readU32(),d=p.add(4).readU32(),t=p.add(8).readU32(),next=12+((a+3)&~3)+((d+3)&~3);
        if(next<12||next>n-j)throw new Error('ELF note size');
        if(t===3&&a===4&&p.add(12).readU32()===0x00554e47&&d>=16&&d<=32)return hex(p.add(16),d);
        j+=next;
      }
    }
    throw new Error('Build ID absent');
  }
  function error(stage,e){errors++;send({event:'offcam-miaparams-abi-error',stage,error:String(e)});}
  function finishStop(){if(stopRequested&&active===0&&!stopped){stopped=true;for(const h of hooks)h.detach();hooks.length=0;}}
  function stringInfo(p){
    const first=p.readU8(),length=checkedStringLength(first,(first&1)?Number(p.add(8).readU64()):0),data=(first&1)?p.add(0x10).readPointer():p.add(1);
    if(data.isNull())throw new Error('Null string data');
    return {length,data,long:!!(first&1)};
  }
  function copyPair(shadow,original,offset){
    const value=original.add(offset).readPointer(),owner=original.add(offset+8).readPointer();
    if(!owner.isNull()){
      const count=Number(owner.add(8).readS64());
      if(!Number.isSafeInteger(count)||count<0||count>1000000)throw new Error('Shared owner count bounds');
      retain(1,owner.add(8));
    }
    shadow.add(offset).writePointer(value);shadow.add(offset+8).writePointer(owner);
  }
  function addPlugin(m){
    const key=m.base.toString();
    if(stopRequested||installed.has(key)||!pluginSpecs[m.name])return;
    try{
      const spec=pluginSpecs[m.name],entry=m.base.add(spec.wrapper);
      // The target legendST may coexist with the privately loaded source plugin.
      if(m.path!==(spec.path||"/data/vendor/camera/leica-moment-nezha28/isolated-v84/nezha28/"+m.name))return;
      if(buildId(m)!==spec.id||hex(entry,16)!==(spec.head||wrapperHead)||hashBytes(bytes(entry,spec.size||wrapperSize))!==spec.hash)throw new Error('Wrong source wrapper identity/hash');
      const h=Interceptor.attach(entry,{
        onEnter(args){
          counts.enter++;
          const caller=Process.findModuleByAddress(this.returnAddress);
          if(!caller||!caller.base.equals(engine.base)){counts.sourceCallerSkipped++;return;}
          if(!this.returnAddress.equals(engine.base.add(engineSpec.returnOffset))){counts.unexpectedTargetCaller++;error('unexpected-target-caller',this.returnAddress.sub(engine.base));return;}
          let constructed=false;
          try{
            const original=args[1],info=stringInfo(original),originalBytes=hex(original,0x88);
            const shadow=Memory.alloc(0x90);shadow.writeByteArray(new Uint8Array(0x90));this.shadow=shadow;constructed=true;
            stringCopy(shadow,info.data,info.length);
            copyPair(shadow,original,0x18);copyPair(shadow,original,0x28);
            Memory.copy(shadow.add(0x38),original.add(0x38),0x50);
            if(!shadow.add(0x88).readPointer().isNull()||hex(shadow.add(0x18),0x70)!==hex(original.add(0x18),0x70))throw new Error('Clone field mismatch');
            const copiedString=stringInfo(shadow);
            if(copiedString.length!==info.length||hex(copiedString.data,info.length)!==hex(info.data,info.length)||
              (info.long&&copiedString.long&&copiedString.data.equals(info.data)))throw new Error('String clone alias/content mismatch');
            const privatePointer=shadow.add(0x80).readPointer();if(!privatePointer.isNull())counts.privateNonNull++;
            this.detail={module:m.name,thread:Process.getCurrentThreadId(),caller:engineSpec.returnOffset,original:original.toString(),shadow:shadow.toString(),stringLength:info.length,privatePointer:privatePointer.toString(),privateOwner:'0x0'};
            this.original=original;this.originalBytes=originalBytes;this.started=Date.now();this.bridged=true;active++;counts.bridged++;args[1]=shadow;
            send({event:'offcam-miaparams-abi-enter',...this.detail});
          }catch(e){if(constructed)try{destroy(this.shadow);}catch(cleanup){error('clone-cleanup',cleanup);}this.shadow=null;error('bridge-'+m.name,e);}
        },
        onLeave(ret){
          if(!this.bridged)return;
          try{
            const unchanged=hex(this.original,0x88)===this.originalBytes;
            if(unchanged)counts.originalUnchanged++;else error('original-mutated',m.name);
            const moved=hex(this.shadow,0x38)==='00'.repeat(0x38)&&this.shadow.add(0x80).readPointer().isNull();
            if(moved)counts.moved++;else counts.notMoved++;
            send({event:'offcam-miaparams-abi-return',...this.detail,status:ret.toInt32(),elapsedMs:Date.now()-this.started,originalUnchanged:unchanged,moved,cloneOwner88:this.shadow.add(0x88).readPointer().toString()});
          }catch(e){error('return-'+m.name,e);}
          finally{
            try{destroy(this.shadow);counts.returned++;}catch(e){error('destroy-'+m.name,e);}
            this.shadow=null;this.original=null;active--;finishStop();
          }
        }
      });
      hooks.push(h);installed.add(key);send({event:'offcam-miaparams-abi-module-ready',module:m.name,path:m.path,buildId:spec.id,offset:spec.wrapper,wrapperHash:spec.hash});
    }catch(e){error('install-'+m.name,e);}
  }
  engine=Process.findModuleByName(engineSpec.name);if(!engine||buildId(engine)!==engineSpec.id)throw new Error('Wrong/absent target engine');
  for(const [offset,head] of [[engineSpec.stringCopy,engineSpec.stringHead],[engineSpec.retain,engineSpec.retainHead],[engineSpec.destroy,engineSpec.destroyHead],[engineSpec.caller,engineSpec.callerHead]])if(hex(engine.base.add(offset),16)!==head)throw new Error('Wrong target helper/caller entry');
  stringCopy=new NativeFunction(engine.base.add(engineSpec.stringCopy),'void',['pointer','pointer','uint64']);
  retain=new NativeFunction(engine.base.add(engineSpec.retain),'int64',['int64','pointer']);
  destroy=new NativeFunction(engine.base.add(engineSpec.destroy),'void',['pointer']);
  const watcher=Process.attachModuleObserver({onAdded(m){if(pluginSpecs[m.name])setImmediate(()=>{if(stopRequested)return;const current=Process.enumerateModules().find(item=>item.base.equals(m.base));if(current)addPlugin(current);});}});
  send({event:'offcam-miaparams-abi-ready',ruleCheck:ruleCheck(),loadsNoPlugins:true,originalAlgorithm:true,ownedClone:true,noMutationBack:true,targetSize:0x88,sourceSize:0x90});
  rpc.exports={stop(){stopRequested=true;watcher.detach();finishStop();return {stopped,deferred:!stopped,active,errors,counts,installed:Array.from(installed),imageQualityAccepted:false};}};
}

trialStops.push(["legend_offcam_miaparams_abi_trial.js",rpc.exports.stop]);})();
(()=>{
'use strict';
// Read-only target LDC V1, bionic abort, and provider libc++ throw observation.
// No native calls, export lookup, image reads, metadata edits, or return changes.
const ldcAbortSpecs={
  'com.xiaomi.plugin.ldc.so':{path:'/odm/lib64/camera/dynamicplugins/com.xiaomi.plugin.ldc.so',id:'337c85bb76b81a78e63a2708e65461b0',sha:'d03e456a1d8a9d9c000ca25d4329d7f33e9bf98ace0787e826ff5e6a522e5ec2',stage:'ldc-v1',va:0xebbc,head:'3f2303d5eb2bb86de923016dfd7b02a9'},
  'libc.so':{path:'/apex/com.android.runtime/lib64/bionic/libc.so',id:'48c4b18304acf519b26457ccbc3d435f',sha:'b963b539545b64aa8fbcaed3228d04bcb6466bfd47055aa16e4ccdcadfdc461e',stage:'abort',va:0x7bd70,head:'3f2303d5ffc302d1fd7b08a9f54b00f9'},
  'libc++.so':{path:'/vendor/lib64/libc++.so',id:'ada37e5198285720b02f7d77fd27626c7782fe29',sha:'2267f93b8b3c9d1967f1833d5f71c7312213c43bb291250cf772800763037fb9',stage:'cxa-throw',va:0x7f264,head:'3f2303d5fd7bbea9f30b00f9fd030091'}
};
// These original blocks execute only after the native key-0 checks fail.
// They remain observable when Frida already instruments bionic abort itself.
const ldcAssertSpecs=[
  {va:0xed28,side:'input',head:'a0ffffd000bc1d91022e0094e0031f2a'},
  {va:0xee84,side:'output',head:'a0ffffd000bc1d91ab2d0094e0031f2a'}
];
function ldcAssertSide(va){const spec=ldcAssertSpecs.find(s=>s.va===va);if(!spec)throw new Error('Unknown LDC assertion site');return spec.side;}
function ldcHookKey(stage,base){return stage+'@'+base.toString();}
// BEGIN LDC_STOP_MAPPING_DIAGNOSTIC: mapping queries only; no code reads or native calls.
function ldcStopMappingSnapshot(records,process,parsePointer){
  const limit=16,rows=[];
  function owner(p){const m=process.findModuleByAddress(p);return m?{path:m.path,name:m.name,base:m.base.toString()}:null;}
  for(const hook of records.slice(0,limit)){
    const row={stage:hook.stage,installedPath:hook.modulePath,moduleBase:hook.moduleBase,
      installedBuildId:hook.moduleBuildId,entry:hook.entry.toString()};
    try{
      row.currentBaseOwner=owner(parsePointer(hook.moduleBase));
      row.currentEntryOwner=owner(hook.entry);
      const range=process.findRangeByAddress(hook.entry);
      row.entryMapped=!!range;
      row.currentRange=range?{base:range.base.toString(),size:range.size,protection:range.protection}:null;
      row.entryExecutable=!!range&&range.protection.includes('x');
      row.moduleIdentityMatches=!!row.currentBaseOwner&&!!row.currentEntryOwner&&
        row.currentBaseOwner.base===hook.moduleBase&&row.currentBaseOwner.path===hook.modulePath&&
        row.currentEntryOwner.base===hook.moduleBase&&row.currentEntryOwner.path===hook.modulePath;
      row.currentBuildIdRead=false;
    }catch(e){row.queryError=String(e);}
    rows.push(row);
  }
  return {readOnly:true,nativeCalls:false,codeBytesRead:false,maximumRows:limit,
    originalHookCount:records.length,omitted:Math.max(0,records.length-limit),rows};
}
// END LDC_STOP_MAPPING_DIAGNOSTIC
// BEGIN LDC_SAFE_STOP: uncertain listeners remain strongly owned until provider restart.
function ldcDetachMappedHooks(records,retained,process,parsePointer){
  const summary={maximumChecked:16,total:records.length,detachRequested:0,retained:0,rows:[]};
  for(let index=0;index<records.length;index++){
    const hook=records[index];let row={stage:hook.stage,moduleBase:hook.moduleBase,entry:hook.entry.toString(),action:'retained'};
    try{
      if(index>=16)throw new Error('Hook check bound');
      const snapshot=ldcStopMappingSnapshot([hook],process,parsePointer);row={...snapshot.rows[0],action:'retained'};
      if(row.queryError)throw new Error(row.queryError);
      if(!row.moduleIdentityMatches||!row.entryMapped||!row.entryExecutable||!row.currentRange.protection.includes('r'))throw new Error('Current module/path/base or RX entry mismatch');
      const endRange=process.findRangeByAddress(hook.entry.add(15));
      if(!endRange||endRange.base.toString()!==row.currentRange.base||endRange.size!==row.currentRange.size||endRange.protection!==row.currentRange.protection)throw new Error('Entry patch span crosses current RX range');
      hook.listener.detach();summary.detachRequested++;row.action='detach-requested';
    }catch(e){retained.push(hook);summary.retained++;row.reason=String(e);}
    if(index<16)summary.rows.push(row);
  }
  summary.omitted=Math.max(0,records.length-16);summary.retainedTotal=retained.length;
  summary.fullyDetached=retained.length===0;summary.restoration='provider-restart';
  summary.requiresProviderRestartBeforeScriptUnload=true;
  return summary;
}
// END LDC_SAFE_STOP
function ldcNameLength(tag,longLength){const n=(tag&1)?longLength:tag>>>1;if(!Number.isSafeInteger(n)||n<0||n>256)throw new Error('Name bound');return n;}
function ldcVectorCount(bytes){if(!Number.isSafeInteger(bytes)||bytes<0||bytes%0x110||bytes>0x110*256)throw new Error('ImageParams vector bound');return bytes/0x110;}
function ldcMapCount(n){if(!Number.isSafeInteger(n)||n<0||n>32)throw new Error('Port map bound');return n;}
function ldcAbortRuleCheck(){
  if(ldcNameLength(8,999)!==4||ldcNameLength(1,256)!==256||ldcVectorCount(0)!==0||ldcVectorCount(0x220)!==2||ldcMapCount(32)!==32)throw new Error('LDC rules');
  let cases=5;for(const [fn,n] of [[ldcVectorCount,-1],[ldcVectorCount,1],[ldcVectorCount,0x110*257],[ldcMapCount,33],[ldcMapCount,-1]]){let rejected=false;try{fn(n);}catch(_){rejected=true;}if(!rejected)throw new Error('Missing bound');cases++;}
  let rejected=false;try{ldcNameLength(1,257);}catch(_){rejected=true;}if(!rejected)throw new Error('Missing name bound');
  if(ldcAssertSide(0xed28)!=='input'||ldcAssertSide(0xee84)!=='output')throw new Error('LDC assertion mapping');
  rejected=false;try{ldcAssertSide(0xed2c);}catch(_){rejected=true;}if(!rejected)throw new Error('Unknown assertion accepted');
  if(ldcHookKey('ldc-v1','0x1000')===ldcHookKey('ldc-v1','0x2000')||ldcHookKey('ldc-v1','0x1000')!==ldcHookKey('ldc-v1','0x1000'))throw new Error('Reload hook identity');
  return {passed:true,cases:cases+5};
}
if(typeof Process==='undefined')console.log(JSON.stringify(ldcAbortRuleCheck()));
else{
  ldcAbortRuleCheck();if(Process.arch!=='arm64'||Process.pointerSize!==8)throw new Error('arm64 required');
  const hooks=[],retainedHooks=[],installed=new Set(),active=new Map(),last=new Map(),timers=new Set();
  const counts={requests:0,returns:0,assertions:0,missingInput0:0,missingOutput0:0,aborts:0,throws:0,throwsSuppressed:0,errors:0};let stopped=false,sequence=0;
  function hex(p,n){return Array.from(new Uint8Array(p.readByteArray(n)),b=>b.toString(16).padStart(2,'0')).join('');}
  function buildId(m){
    const b=m.base;if(b.readU32()!==0x464c457f||b.add(4).readU8()!==2||b.add(5).readU8()!==1)throw new Error('ELF identity');
    const off=Number(b.add(32).readU64()),size=b.add(54).readU16(),count=b.add(56).readU16();if(off>4096||size!==56||count>32)throw new Error('ELF headers bound');
    for(let i=0;i<count;i++){const ph=b.add(off+i*size);if(ph.readU32()!==4)continue;const va=Number(ph.add(16).readU64()),n=Number(ph.add(40).readU64());if(n>4096)throw new Error('ELF notes bound');
      for(let j=0;j+12<=n;){const p=b.add(va+j),a=p.readU32(),d=p.add(4).readU32(),t=p.add(8).readU32(),next=12+((a+3)&~3)+((d+3)&~3);if(next<12||next>n-j)throw new Error('ELF note size');if(t===3&&a===4&&p.add(12).readU32()===0x00554e47&&d>=16&&d<=32)return hex(p.add(16),d);j+=next;}}
    throw new Error('Build ID absent');
  }
  function error(stage,e){counts.errors++;send({event:'ldc-abort-observer-error',stage,error:String(e)});}
  function name(p){const tag=p.readU8(),n=ldcNameLength(tag,(tag&1)?Number(p.add(8).readU64()):0);if(!n)return '';const data=(tag&1)?p.add(16).readPointer():p.add(1),bytes=new Uint8Array(data.readByteArray(n)),nul=bytes.indexOf(0);return nul===0?'':data.readUtf8String(nul<0?n:nul);}
  function cString(p){const range=Process.findRangeByAddress(p);if(!range||!range.protection.includes('r'))throw new Error('Type name unreadable');const n=Math.min(256,Number(range.base.add(range.size).sub(p).toString())),bytes=new Uint8Array(p.readByteArray(n)),nul=bytes.indexOf(0);if(nul<0)throw new Error('Type name bound');return nul===0?'':p.readUtf8String(nul);}
  function address(p){const result={raw:p.toString()};try{p=p.strip();}catch(_){}result.address=p.toString();try{const m=Process.findModuleByAddress(p);if(m){result.path=m.path;result.offset=p.sub(m.base).toString();}}catch(e){result.readError=String(e);}return result;}
  function nextNode(node,end){let p=node;const right=node.add(8).readPointer();if(!right.isNull()){p=right;for(let i=0;i<64;i++){const left=p.readPointer();if(left.isNull())return p;p=left;}}else{for(let i=0;i<64;i++){const parent=p.add(16).readPointer();if(parent.equals(end)||!parent.add(8).readPointer().equals(p))return parent;p=parent;}}throw new Error('Port iterator bound');}
  function ports(map){
    const size=ldcMapCount(Number(map.add(16).readU64())),end=map.add(8),items=[],seen=new Set();let node=map.readPointer();
    for(let i=0;i<size;i++){if(node.isNull()||node.equals(end)||seen.has(node.toString()))throw new Error('Port iterator shape');seen.add(node.toString());const begin=node.add(0x28).readPointer(),finish=node.add(0x30).readPointer(),count=ldcVectorCount(Number(finish.sub(begin).toString())),samples=[];
      for(let j=0;j<Math.min(count,2);j++){const image=begin.add(j*0x110);samples.push({address:image.toString(),format:image.readU32(),width:image.add(4).readU32(),height:image.add(8).readU32(),headU32AtC:image.add(0xc).readU32(),metadata40:image.add(0x40).readPointer().toString(),metadata50:image.add(0x50).readPointer().toString()});}
      items.push({port:node.add(0x20).readU32(),buffers:count,samples});node=nextNode(node,end);}
    if(!node.equals(end))throw new Error('Port map size mismatch');return {address:map.toString(),size,ports:items};
  }
  function trace(context){try{return Thread.backtrace(context,Backtracer.ACCURATE).slice(0,32).map(address);}catch(e){return {readError:String(e)};}}
  function stack(context){
    const result={sp:context.sp.toString(),maxBytes:0x1000,words:[],framePointers:[]};
    try{const range=Process.findRangeByAddress(context.sp);if(!range||!range.protection.includes('r'))throw new Error('Stack unreadable');const remaining=Number(range.base.add(range.size).sub(context.sp).toString()),n=Math.min(0x1000,remaining);for(let i=0;i+8<=n;i+=8)result.words.push(context.sp.add(i).readPointer().toString());}catch(e){result.stackReadError=String(e);}
    try{let fp=context.x29;const seen=new Set();for(let i=0;i<16;i++){const key=fp.toString();if(seen.has(key)||fp.compare(context.sp)<0||Number(fp.sub(context.sp).toString())>0x10000)break;seen.add(key);const parent=fp.readPointer(),lr=fp.add(8).readPointer();result.framePointers.push({fp:key,parent:parent.toString(),lr:address(lr)});if(parent.compare(fp)<=0)break;fp=parent;}}catch(e){result.fpReadError=String(e);}
    return result;
  }
  function keepHook(m,stage,p,listener){
    hooks.push({moduleBase:m.base.toString(),modulePath:m.path,moduleBuildId:ldcAbortSpecs[m.name].id,entry:p,stage,listener:Interceptor.attach(p,listener)});
    installed.add(ldcHookKey(stage,m.base));
  }
  function removeHooks(m){
    const base=m.base.toString();
    for(let i=hooks.length-1;i>=0;i--)if(hooks[i].moduleBase===base){
      const hook=hooks.splice(i,1)[0];installed.delete(ldcHookKey(hook.stage,base));
      try{hook.listener.detach();}catch(e){error('unload-hook-'+hook.stage,e);}
    }
    for(const [thread,items] of active)if(items.some(item=>item.moduleBase===base))active.delete(thread);
    for(const [thread,item] of last)if(item.moduleBase===base)last.delete(thread);
    send({event:'ldc-abort-observer-module-removed',path:m.path,base});
  }
  function installAssertions(m,spec){
    for(const site of ldcAssertSpecs){
      const stage='ldc-assert-'+site.side,p=m.base.add(site.va);
      if(installed.has(ldcHookKey(stage,m.base)))continue;
      if(hex(p,16)!==site.head)throw new Error('Wrong entry '+stage);
      keepHook(m,stage,p,{onEnter(){
        const thread=this.threadId,pending=active.get(thread),current=pending&&pending[pending.length-1],request=this.context.x20;
        counts.assertions++;counts[site.side==='input'?'missingInput0':'missingOutput0']++;
        const item={event:'ldc-original-port0-assertion',side:ldcAssertSide(site.va),assertedMissingPort:0,site:address(p),thread,
          request:request.toString(),ldcActive:current||null,lastLdcOnThread:last.get(thread)||null,
          requestMatchesActive:!!current&&current.request===request.toString(),backtrace:trace(this.context)};
        for(const [key,map] of [['input',request],['output',request.add(0x18)]])try{item[key]=ports(map);}catch(e){item[key+'ReadError']=String(e);counts.errors++;}
        send(item);
      }});
      send({event:'ldc-abort-observer-module-ready',stage,path:m.path,base:m.base.toString(),buildId:spec.id,sourceFileSha256:spec.sha,entry:p.toString(),readOnly:true});
    }
  }
  function install(m){
    const spec=ldcAbortSpecs[m.name];if(stopped||!spec||m.path!==spec.path||installed.has(ldcHookKey(spec.stage,m.base)))return;
    try{if(buildId(m)!==spec.id)throw new Error('Wrong identity '+spec.stage);const p=m.base.add(spec.va);if(hex(p,16)!==spec.head)throw new Error('Wrong entry '+spec.stage);
      const listener=spec.stage==='ldc-v1'?{
        onEnter(args){this.thread=this.threadId;this.started=Date.now();this.detail={id:++sequence,thread:this.thread,moduleBase:m.base.toString(),object:args[0].toString(),request:args[1].toString(),caller:address(this.returnAddress)};counts.requests++;const pending=active.get(this.thread)||[];pending.push(this.detail);active.set(this.thread,pending);last.set(this.thread,this.detail);if(last.size>64)last.delete(last.keys().next().value);
          for(const [key,read] of [['instance',()=>name(args[0].add(0x88))],['input',()=>ports(args[1])],['output',()=>ports(args[1].add(0x18))],['requestU32At48',()=>args[1].add(0x48).readU32()],['timestamp58',()=>args[1].add(0x58).readU64().toString()]])try{this.detail[key]=read();}catch(e){this.detail[key+'ReadError']=String(e);counts.errors++;}
          this.detail.metadataContentRead=false;this.detail.instanceIsOriginalGraphNodeName=true;send({event:'ldc-original-v1-enter',...this.detail});},
        onLeave(ret){counts.returns++;send({event:'ldc-original-v1-return',...this.detail,status:ret.toInt32(),rawReturn:ret.toString(),elapsedMs:Date.now()-this.started});const pending=active.get(this.thread);if(pending){pending.pop();if(!pending.length)active.delete(this.thread);}}
      }:{onEnter(args){
        const abort=spec.stage==='abort';if(abort)counts.aborts++;else{counts.throws++;if(counts.throws>32){counts.throwsSuppressed++;return;}}
        const thread=this.threadId,pending=active.get(thread),current=pending&&pending[pending.length-1];const item={event:abort?'ldc-observed-abort':'ldc-observed-cxa-throw',thread,caller:address(this.returnAddress),ldcActive:current||null,lastLdcOnThread:last.get(thread)||null,backtrace:trace(this.context),stack:stack(this.context)};
        if(!abort){item.exception=args[0].toString();item.typeInfo=args[1].toString();item.destructor=address(args[2]);try{item.typeName=cString(args[1].add(8).readPointer());}catch(e){item.typeNameReadError=String(e);}}
        send(item);
      }};
      keepHook(m,spec.stage,p,listener);send({event:'ldc-abort-observer-module-ready',stage:spec.stage,path:m.path,base:m.base.toString(),buildId:spec.id,sourceFileSha256:spec.sha,entry:p.toString(),readOnly:true});
      if(spec.stage==='ldc-v1')installAssertions(m,spec);
    }catch(e){error('install-'+spec.stage,e);}
  }
  // No lookup/interception inside the synchronous loader notification.
  const watcher=Process.attachModuleObserver({onAdded(m){if(!ldcAbortSpecs[m.name]||m.path!==ldcAbortSpecs[m.name].path)return;const timer=setTimeout(()=>{timers.delete(timer);if(stopped)return;const current=Process.findModuleByAddress(m.base);if(current&&current.base.equals(m.base))install(current);},100);timers.add(timer);},onRemoved(m){if(!stopped&&ldcAbortSpecs[m.name]&&m.path===ldcAbortSpecs[m.name].path)removeHooks(m);}});
  send({event:'ldc-abort-observer-ready',readOnly:true,nativeCalls:false,exportLookup:false,waitsForOriginalPlugins:true,ruleCheck:ldcAbortRuleCheck()});
  rpc.exports={stop(){stopped=true;watcher.detach();for(const timer of timers)clearTimeout(timer);timers.clear();const detachSummary=ldcDetachMappedHooks(hooks,retainedHooks,Process,ptr);hooks.length=0;return {readOnly:true,counts,installed:Array.from(installed),active:Array.from(active.entries()),detachSummary,imageQualityAccepted:false};}};
}

trialStops.push(["observe_ldc_abort_safe_stop_trial.js",rpc.exports.stop]);})();
(()=>{
'use strict';
// Read-only JPEG node instance 1 ownership snapshots at two complete function entries.
// Never calls native code, changes arguments/returns, reads freed descriptors, or hooks free.
const chiJpegSpec={path:'/odm/lib64/hw/camera.qcom.core.so',buildId:'77dc5f7f3a0798b5705cdd2e57092d86',sha256:'821f643b84d3a37e102de68905dc29ca2fe099bfaf73b2e9c1a7573f7117a497',
  create:0x391530,destroy:0x3987f0,
  guards:[
    [0x391530,'3f2303d5fd7bbaa9fc6f01a9fa6702a9'],
    [0x3987f0,'5f2403d5611200b43f2303d5fd7bbca9'],
    // Read-only code guards for raw stride 0x80, internal stride 0x58 and property offsets.
    [0x394454,'3c1e198b3913039b800740fd201700fd985340b9381b00b9'],
    [0x39450c,'9f6100711022cc1a0802090a2c6a34b8'],
    [0x394544,'4fab4994261340f9c400148b800400f9'],
    [0x398890,'006878f8e1031f2ae2031faae3031f2ae49a4994c01240f9']
  ]};
function chiJpegBound(n,max,label){if(!Number.isSafeInteger(n)||n<0||n>max)throw new Error(label+' bound');return n;}
function chiJpegIsNode(id,instance){return id===65537&&instance===1;}
function chiJpegValueBound(id,internal){return internal&&[6,16,21,24].includes(id)?4:128;}
function chiJpegDiff(before,after){
  if(!before)return {creationObserved:false};
  const changes=[];
  for(const key of ['nodeCount','nodesPointer'])if(before[key]!==after[key])changes.push(key);
  const a=before.jpegNodes||[],b=after.jpegNodes||[];
  if(a.length!==b.length)changes.push('jpegNodeCount');
  for(let i=0;i<Math.max(a.length,b.length);i++){
    if(!a[i]||!b[i]){changes.push('node['+i+']');continue;}
    for(const key of ['index','address','propertyCount','propertiesPointer','readError'])if(a[i][key]!==b[i][key])changes.push('node['+i+'].'+key);
    const ap=a[i].properties||[],bp=b[i].properties||[];
    for(let j=0;j<Math.max(ap.length,bp.length);j++){
      if(!ap[j]||!bp[j]){changes.push('node['+i+'].property['+j+']');continue;}
      for(const key of ['id','valuePointer','valueHex','terminated','readError'])if(ap[j][key]!==bp[j][key])changes.push('node['+i+'].property['+j+'].'+key);
    }
  }
  if(before.readError!==after.readError)changes.push('readError');
  return {creationObserved:true,changed:changes.length>0,changes};
}
function chiJpegRules(){
  if(!chiJpegIsNode(65537,1)||chiJpegIsNode(65537,0)||chiJpegIsNode(65536,1))throw new Error('JPEG1 filter');
  if(chiJpegValueBound(6,true)!==4||chiJpegValueBound(24,true)!==4||chiJpegValueBound(6,false)!==128||chiJpegValueBound(25,true)!==128)throw new Error('Value bounds');
  for(const n of [-1,129,NaN,1.5]){let rejected=false;try{chiJpegBound(n,128,'nodes');}catch(_){rejected=true;}if(!rejected)throw new Error('Missing node bound');}
  const before={nodeCount:1,nodesPointer:'a',jpegNodes:[{index:0,address:'b',propertyCount:1,propertiesPointer:'c',properties:[{id:1,valuePointer:'d',valueHex:'313200',terminated:true}]}]};
  const same=JSON.parse(JSON.stringify(before)),changed=JSON.parse(JSON.stringify(before));changed.jpegNodes[0].properties[0].valuePointer='bad';
  if(chiJpegDiff(before,same).changed||!chiJpegDiff(before,changed).changes.includes('node[0].property[0].valuePointer')||chiJpegDiff(null,same).creationObserved)throw new Error('Snapshot comparison');
  return {passed:true,cases:14};
}
if(typeof Process==='undefined')console.log(JSON.stringify(chiJpegRules()));
else{
  chiJpegRules();if(Process.arch!=='arm64'||Process.pointerSize!==8)throw new Error('arm64 required');
  const chiJpegHooks=[],chiJpegRecords=new Map(),chiJpegTimers=new Set();
  const chiJpegCounts={creates:0,jpegCreates:0,destroys:0,jpegDestroys:0,destroyReturns:0,errors:0,evictions:0};
  let chiJpegStopped=false,chiJpegBase=null,chiJpegSequence=0;
  function chiJpegHex(bytes){return Array.from(bytes,b=>b.toString(16).padStart(2,'0')).join('');}
  function chiJpegUntag(p){return p.and(ptr('0x00ffffffffffffff'));}
  function chiJpegKey(p){return chiJpegUntag(p).toString();}
  function chiJpegReadable(p,n,alignment){
    p=chiJpegUntag(p);if(p.isNull()||(alignment>1&&!p.and(ptr(alignment-1)).isNull()))throw new Error('Null or misaligned pointer '+p);
    const r=Process.findRangeByAddress(p);if(!r||!r.protection.includes('r')||r.base.add(r.size).sub(p).compare(ptr(n))<0)throw new Error('Unreadable pointer '+p+' size '+n);
    return p;
  }
  function chiJpegBytes(p,n){return new Uint8Array(chiJpegReadable(p,n,1).readByteArray(n));}
  function chiJpegBuildId(m){
    const b=m.base;if(b.readU32()!==0x464c457f||b.add(4).readU8()!==2||b.add(5).readU8()!==1)throw new Error('ELF identity');
    const off=Number(b.add(32).readU64()),size=b.add(54).readU16(),count=b.add(56).readU16();if(off>4096||size!==56||count>32)throw new Error('ELF headers bound');
    for(let i=0;i<count;i++){const ph=b.add(off+i*size);if(ph.readU32()!==4)continue;const va=Number(ph.add(16).readU64()),n=Number(ph.add(40).readU64());if(n>4096)throw new Error('ELF notes bound');
      for(let j=0;j+12<=n;){const p=b.add(va+j),a=p.readU32(),d=p.add(4).readU32(),t=p.add(8).readU32(),next=12+((a+3)&~3)+((d+3)&~3);if(next<12||next>n-j)throw new Error('ELF note size');if(t===3&&a===4&&p.add(12).readU32()===0x00554e47&&d>=16&&d<=32)return chiJpegHex(new Uint8Array(p.add(16).readByteArray(d)));j+=next;}}
    throw new Error('Build ID absent');
  }
  function chiJpegAddress(p){const out={raw:p.toString()};try{p=p.strip();}catch(_){}out.address=p.toString();const m=Process.findModuleByAddress(p);if(m){out.path=m.path;out.offset=p.sub(m.base).toString();}return out;}
  function chiJpegError(stage,e){chiJpegCounts.errors++;send({event:'chi-jpeg-property-observer-error',stage,error:String(e),readOnly:true});}
  function chiJpegString(p,max,alignment){
    p=chiJpegReadable(p,1,alignment);const r=Process.findRangeByAddress(p),remaining=Number(r.base.add(r.size).sub(p).toString()),n=Math.min(max,remaining),bytes=[];let terminated=false;
    for(let i=0;i<n;i++){const value=p.add(i).readU8();bytes.push(value);if(value===0){terminated=true;break;}}
    const content=terminated?bytes.slice(0,-1):bytes;
    return {valueHex:chiJpegHex(bytes),valueText:content.map(b=>b>=32&&b<127?String.fromCharCode(b):'\\x'+b.toString(16).padStart(2,'0')).join(''),terminated,readBound:max};
  }
  function chiJpegProperties(pointer,count,internal){
    chiJpegBound(count,32,'properties');if(!count)return [];
    const base=chiJpegReadable(pointer,count*16,8),items=[];
    for(let i=0;i<count;i++){
      const p=base.add(i*16),id=p.readU32(),value=p.add(8).readPointer(),item={index:i,address:p.toString(),id,valuePointer:value.toString(),valueAddress:chiJpegKey(value)};
      try{Object.assign(item,chiJpegString(value,chiJpegValueBound(id,internal),internal?8:1));}catch(e){item.readError=String(e);chiJpegCounts.errors++;}
      items.push(item);
    }
    return items;
  }
  function chiJpegSnapshot(pointer,internal){
    const out={descriptor:pointer.toString(),descriptorAddress:chiJpegKey(pointer),layout:internal?'internal-0x58':'raw-0x80',jpegNodes:[]};
    try{
      const p=chiJpegReadable(pointer,16,8),count=chiJpegBound(p.add(internal?0:4).readU32(),128,'nodes'),nodes=p.add(8).readPointer();
      out.nodeCount=count;out.nodesPointer=nodes.toString();if(!count)return out;
      const stride=internal?0x58:0x80,base=chiJpegReadable(nodes,count*stride,8);
      for(let i=0;i<count;i++){
        const node=base.add(i*stride),id=node.add(internal?0x28:8).readU32(),instance=node.add(internal?0x2c:12).readU32();
        if(!chiJpegIsNode(id,instance))continue;
        const item={index:i,address:node.toString(),id,instance};out.jpegNodes.push(item);
        try{item.propertyCount=node.add(internal?0x18:0x50).readU32();const properties=node.add(internal?0x20:0).readPointer();item.propertiesPointer=properties.toString();item.properties=chiJpegProperties(properties,item.propertyCount,internal);}catch(e){item.readError=String(e);chiJpegCounts.errors++;}
      }
    }catch(e){out.readError=String(e);chiJpegCounts.errors++;}
    return out;
  }
  function chiJpegOwnership(raw,internal){
    return internal.jpegNodes.map((node,i)=>({index:node.index,properties:(node.properties||[]).map((property,j)=>{
      const source=raw.jpegNodes[i]&&raw.jpegNodes[i].properties&&raw.jpegNodes[i].properties[j];
      return {index:j,id:property.id,sourceId:source?source.id:null,valuePointerDistinct:source?property.valueAddress!==source.valueAddress:null,valueBytesEqual:source?property.valueHex===source.valueHex:null};
    })}));
  }
  function chiJpegInstall(m){
    if(chiJpegStopped||chiJpegBase!==null||m.path!==chiJpegSpec.path)return;
    try{
      if(chiJpegBuildId(m)!==chiJpegSpec.buildId)throw new Error('Wrong core Build ID');
      for(const [va,expected] of chiJpegSpec.guards)if(chiJpegHex(chiJpegBytes(m.base.add(va),expected.length/2))!==expected)throw new Error('Core code guard '+va.toString(16));
      const createHook=Interceptor.attach(m.base.add(chiJpegSpec.create),{
        onEnter(args){
          chiJpegCounts.creates++;this.chiJpegId=++chiJpegSequence;this.chiJpegInput=chiJpegSnapshot(args[2],false);this.chiJpegCaller=chiJpegAddress(this.returnAddress);
          if(this.chiJpegInput.jpegNodes.length)try{this.chiJpegName=chiJpegString(args[1],192,1);}catch(e){this.chiJpegName={readError:String(e)};chiJpegCounts.errors++;}
        },
        onLeave(ret){
          if(ret.isNull())return;const internal=chiJpegSnapshot(ret,true);if(!internal.jpegNodes.length&&!this.chiJpegInput.jpegNodes.length)return;
          chiJpegCounts.jpegCreates++;const row={id:this.chiJpegId,thread:this.threadId,pipelineName:this.chiJpegName||null,caller:this.chiJpegCaller,input:this.chiJpegInput,created:internal,ownership:chiJpegOwnership(this.chiJpegInput,internal)};
          // Store copied JS values only. No metadata references or native ownership are retained.
          const key=chiJpegKey(ret);chiJpegRecords.set(key,row);if(chiJpegRecords.size>64){chiJpegRecords.delete(chiJpegRecords.keys().next().value);chiJpegCounts.evictions++;}
          send({event:'chi-jpeg-property-created',...row,readOnly:true});
        }
      });
      chiJpegHooks.push(createHook);
      try{chiJpegHooks.push(Interceptor.attach(m.base.add(chiJpegSpec.destroy),{
        onEnter(args){
          chiJpegCounts.destroys++;this.chiJpegKey=chiJpegKey(args[1]);const record=chiJpegRecords.get(this.chiJpegKey),current=chiJpegSnapshot(args[1],true);
          this.chiJpegRelevant=!!record||current.jpegNodes.length>0;if(!this.chiJpegRelevant)return;
          chiJpegCounts.jpegDestroys++;send({event:'chi-jpeg-property-destroy-enter',thread:this.threadId,id:record?record.id:null,pipelineName:record?record.pipelineName:null,caller:chiJpegAddress(this.returnAddress),current,comparison:chiJpegDiff(record?record.created:null,current),readOnly:true});
        },
        onLeave(){
          if(!this.chiJpegRelevant)return;chiJpegCounts.destroyReturns++;
          // The native function has freed the descriptor: do not read it here.
          send({event:'chi-jpeg-property-destroy-return',thread:this.threadId,descriptorAddress:this.chiJpegKey,descriptorReadAfterFree:false,readOnly:true});chiJpegRecords.delete(this.chiJpegKey);
        }
      }));}catch(e){createHook.detach();chiJpegHooks.length=0;throw e;}
      chiJpegBase=m.base.toString();send({event:'chi-jpeg-property-observer-ready',path:m.path,base:chiJpegBase,buildId:chiJpegSpec.buildId,sourceFileSha256:chiJpegSpec.sha256,entries:[chiJpegSpec.create,chiJpegSpec.destroy],midFunctionHooks:false,nativeCalls:false,readOnly:true,ruleCheck:chiJpegRules()});
    }catch(e){chiJpegError('install',e);}
  }
  const chiJpegWatcher=Process.attachModuleObserver({onAdded(m){if(m.path!==chiJpegSpec.path)return;const timer=setTimeout(()=>{chiJpegTimers.delete(timer);if(chiJpegStopped)return;const current=Process.findModuleByAddress(m.base);if(current&&current.base.equals(m.base))chiJpegInstall(current);},100);chiJpegTimers.add(timer);},onRemoved(m){if(m.path!==chiJpegSpec.path||chiJpegBase!==m.base.toString())return;for(const hook of chiJpegHooks)hook.detach();chiJpegHooks.length=0;chiJpegRecords.clear();chiJpegBase=null;send({event:'chi-jpeg-property-observer-module-removed',readOnly:true});}});
  rpc.exports={stop(){chiJpegStopped=true;chiJpegWatcher.detach();for(const timer of chiJpegTimers)clearTimeout(timer);chiJpegTimers.clear();for(const hook of chiJpegHooks)hook.detach();chiJpegHooks.length=0;const result={readOnly:true,counts:chiJpegCounts,unreturnedDescriptors:Array.from(chiJpegRecords.keys()),descriptorReadAfterFree:false};chiJpegRecords.clear();return result;}};
}

trialStops.push(["observe_chi_jpeg_property_trial.js",rpc.exports.stop]);})();
(()=>{
'use strict';
// Independent optional callback for the existing exact GetRealCCT entry observer.
// No new hooks, no replacement, no metadata writes, no native pointers retained.
// VideoExif diagnostic is opt-in at the existing original helper return, before fallback.
const cctContractNames=[
  ['realCCT','com.xiaomi.camera.statsawb.realCCT'],
  ['oldAWBCCT','org.quic.camera2.statsconfigs.AWBFrameControlCCT'],
  ['oldAWB','com.qti.stats.internal.perFrame.frameControl.AWBFrameControl'],
  ['videoDebugAWBCCT','com.xiaomi.camera.videoDebugInfo.awbCCT']
];
const cctContractTypeBytes=[1,4,4,8,8,8];
function cctContractBound(n,max,label){if(!Number.isSafeInteger(n)||n<0||n>max)throw new Error(label+' bound');return n;}
function cctVideoDebugDecode(reader,row,data){
  row.producerField='VideoExif+0x88 = ColorSync SATAlgoInfo+8, before ColorPreference';
  row.acceptedRangePolicy=[1000,20000]; // Diagnostic admission only; no conversion or bridge use.
  if(row.type!==0||row.count!==42){row.decodeSkipped='expected BYTE/count42';return row;}
  const p=reader.check(data,42,1),hex=reader.hex(p,42);row.firstBytesHex=hex;
  row.headerU16LE=parseInt(hex.slice(2,4)+hex.slice(0,2),16);
  if(row.headerU16LE!==0x0430){row.decodeSkipped='expected header0x0430';return row;}
  // Byte decode intentionally accepts the producer's unaligned u32 at blob+0x1e.
  row.satCctRawU32At1e=parseInt(hex.slice(66,68)+hex.slice(64,66)+hex.slice(62,64)+hex.slice(60,62),16);
  row.accepted=Number.isInteger(row.satCctRawU32At1e)&&row.satCctRawU32At1e>=1000&&row.satCctRawU32At1e<=20000;
  if(!row.accepted)row.decodeSkipped='CCT outside diagnostic range';
  return row;
}
function cctContractDecode(reader,entry,kind){
  const [tag,index,type,reserved,countValue,data]=entry,count=Number(countValue.toString());
  const row={tag:Number(tag),index:Number(index),type:Number(type),reserved:Number(reserved),count,data:reader.key(data)};
  if(row.type===6||count===0||reader.isNull(data)){row.present=false;return row;}
  cctContractBound(count,1048576,'entry count');cctContractBound(row.type,5,'entry type');
  if(kind==='videoDebugAWBCCT'){row.present=true;return cctVideoDebugDecode(reader,row,data);}
  const available=count*cctContractTypeBytes[row.type],needed=kind==='oldAWB'?16:4;
  row.present=true;row.availableBytes=available;
  if(available<needed){row.decodeSkipped='short entry';return row;}
  const p=reader.check(data,needed,1);row.firstBytesHex=reader.hex(p,needed);
  if(kind==='oldAWB'){
    row.qcomFirst16={gainFloat0:reader.f32(p),gainFloat1:reader.f32(reader.add(p,4)),gainFloat2:reader.f32(reader.add(p,8)),cctRawU32At0c:reader.u32(reader.add(p,12))};
    row.qcomFirst16.allThreeGainsFinitePositive=[row.qcomFirst16.gainFloat0,row.qcomFirst16.gainFloat1,row.qcomFirst16.gainFloat2].every(v=>Number.isFinite(v)&&v>0);
  }else{
    row.rawU32=reader.u32(p);row.rawI32=reader.i32(p);row.rawF32=reader.f32(p);
    row.typedScalar=row.type===1?row.rawI32:row.type===2?row.rawF32:null;
    row.typedScalarKind=row.type===1?'int32':row.type===2?'float32':'unclassified';
  }
  return row;
}
if(typeof Process==='undefined'){
  if(typeof module!=='undefined')module.exports={names:cctContractNames,typeBytes:cctContractTypeBytes,bound:cctContractBound,decode:cctContractDecode};
}else{
  if(Process.arch!=='arm64'||Process.pointerSize!==8)throw new Error('arm64 required');
  const cctContractSpec={path:'/odm/lib64/libcom.xiaomi.metadatautils.so',buildId:'3c38d5e1c4299ddc32bd8cd950c967ff',find:0xdf30,findGuard:'3f2303d5ff0301d1fd7b01a9f51300f9'};
  const cctContractCounts={calls:0,completed:0,errors:0,rejected:0,limitSkipped:0,compatReads:0};let cctContractStopped=false,cctContractNative=null;
  const cctVideoCounts={calls:0,completed:0,errors:0,limitSkipped:0};
  function cctContractUntag(p){return p.and(ptr('0x00ffffffffffffff'));}
  function cctContractCheck(p,n,alignment){
    cctContractBound(n,4096,'read bytes');const canonical=cctContractUntag(p);
    if(canonical.isNull()||!canonical.and(ptr(alignment-1)).isNull())throw new Error('null/misaligned '+canonical);
    const range=Process.findRangeByAddress(canonical);
    if(!range||!range.protection.includes('r')||range.base.add(range.size).sub(canonical).compare(ptr(n))<0)throw new Error('unreadable '+canonical+' size '+n);
    return p; // Preserve the original allocation tag for actual reads/native calls.
  }
  function cctContractHex(p,n){return Array.from(new Uint8Array(cctContractCheck(p,n,1).readByteArray(n)),x=>x.toString(16).padStart(2,'0')).join('');}
  const cctContractReader={key:p=>cctContractUntag(p).toString(),isNull:p=>p.isNull(),check:cctContractCheck,add:(p,n)=>p.add(n),hex:cctContractHex,u32:p=>p.readU32(),i32:p=>p.readS32(),f32:p=>p.readFloat()};
  function cctContractBuildId(m){
    const b=cctContractCheck(m.base,64,8);if(b.readU32()!==0x464c457f||b.add(4).readU8()!==2||b.add(5).readU8()!==1)throw new Error('ELF64LE');
    const off=Number(b.add(32).readU64()),size=b.add(54).readU16(),count=b.add(56).readU16();cctContractBound(off,4096,'ELF phoff');cctContractBound(count,32,'ELF phnum');if(size!==56)throw new Error('ELF phentsize');
    for(let i=0;i<count;i++){const ph=cctContractCheck(b.add(off+i*size),56,8);if(ph.readU32()!==4)continue;const va=Number(ph.add(16).readU64()),n=Number(ph.add(40).readU64());cctContractBound(va,m.size,'ELF note VA');cctContractBound(n,4096,'ELF note bytes');const notes=cctContractCheck(b.add(va),n,4);
      for(let j=0;j+12<=n;){const p=notes.add(j),a=p.readU32(),d=p.add(4).readU32(),t=p.add(8).readU32(),next=12+((a+3)&~3)+((d+3)&~3);if(next<12||next>n-j)throw new Error('ELF note bound');if(t===3&&a===4&&p.add(12).readU32()===0x00554e47&&d>=8&&d<=32)return cctContractHex(p.add(16),d);j+=next;}}
    throw new Error('Build ID absent');
  }
  function cctContractGetNative(){
    const modules=Process.enumerateModules().filter(m=>m.path===cctContractSpec.path);if(modules.length!==1)throw new Error('Exact metadatautils module');const m=modules[0];
    if(cctContractNative&&cctContractNative.base===m.base.toString())return cctContractNative;
    if(cctContractBuildId(m)!==cctContractSpec.buildId||cctContractHex(m.base.add(cctContractSpec.find),16)!==cctContractSpec.findGuard)throw new Error('Metadata find identity/entry guard');
    const find=new NativeFunction(m.base.add(cctContractSpec.find),['uint','uint','int','uint','uint64','pointer'],['pointer','pointer']);
    cctContractNative={base:m.base.toString(),find,names:cctContractNames.map(([kind,name])=>({kind,name,key:Memory.allocUtf8String(name)}))};return cctContractNative;
  }
  function cctContractReadPair(sharedPair,includeVideo=false){
    const pair=cctContractCheck(sharedPair,16,8),metadata=pair.readPointer(),owner=pair.add(8).readPointer();
    cctContractCheck(metadata,0x80,8);cctContractCheck(owner,16,8);
    const native=cctContractGetNative(),values=native.names.filter(item=>includeVideo||item.kind!=='videoDebugAWBCCT').map(item=>({kind:item.kind,name:item.name,...cctContractDecode(cctContractReader,native.find(metadata,item.key),item.kind)}));
    return {metadata:cctContractReader.key(metadata),owner:cctContractReader.key(owner),values};
  }
  function cctContractReadForCompatibility(sharedPair,context,includeVideo=false){
    if(cctContractStopped)throw new Error('CCT reader stopped');
    if(!context||context.kind!=='cct'||context.callerOffset!==0x9810||!Number.isInteger(context.sequence)||context.sequence<1)throw new Error('Exact compatibility context');
    cctContractCounts.compatReads++;
    const modules=Process.enumerateModules().filter(m=>m.path==='/data/vendor/camera/leica-moment-nezha28/m9-runtime/lib/libmetadataHelper.so');
    if(modules.length!==1||cctContractBuildId(modules[0])!=='f104c12664f3260b6238fe1901654a59')throw new Error('Source helper identity');
    const helper=modules[0],vptr=cctContractCheck(context.helperThis,8,8).readPointer();
    if(!vptr.equals(helper.base.add(0x48768))||!cctContractCheck(vptr.add(0x2c0),8,8).readPointer().equals(helper.base.add(0x277dc)))throw new Error('Source helper vptr/CCT slot');
    return cctContractReadPair(sharedPair,includeVideo);
  }
  function cctContractSample(sharedPair,context){
    if(cctContractStopped)return;
    // Caller identity and shared_ptr argument originate from the existing guarded source helper entry.
    if(!context||context.kind!=='cct'||context.callerOffset!==0x9810){cctContractCounts.rejected++;return;}
    if(cctContractCounts.calls>=2){cctContractCounts.limitSkipped++;return;}
    const call=++cctContractCounts.calls;
    try{
      const reading=cctContractReadPair(sharedPair);
      // The original helper/caller owns this live shared_ptr. Only copied numbers/strings leave this callback.
      cctContractCounts.completed++;send({event:'m9-cct-contract-values',call,sequence:context.sequence,thread:context.thread,...reading,
        units:'No conversion: raw vendor scalar and Qcom AWB+0xc u32 recorded; units require actual value agreement',nativeReadOnlyCalls:3,newHooks:false,metadataWritten:false,originalCctReturnChanged:false,readOnly:true});
    }catch(e){cctContractCounts.errors++;send({event:'m9-cct-contract-read-error',call,error:String(e),readOnly:true,metadataWritten:false});}
  }
  function cctVideoSampleAfterOriginal(sharedPair,output,context){
    if(cctContractStopped)return;
    if(cctVideoCounts.calls>=2){cctVideoCounts.limitSkipped++;return;}
    const call=++cctVideoCounts.calls;
    try{
      if(!context||!Number.isInteger(context.originalStatus))throw new Error('Original status required');
      const originalOutput=cctContractCheck(output,4,4).readU32();
      const reading=cctContractReadForCompatibility(sharedPair,context,true);
      cctVideoCounts.completed++;
      send({event:'m9-cct-videoexif-values',call,sequence:context.sequence,thread:context.thread,...reading,
        originalStatus:context.originalStatus,originalOutput,observedAt:'original-helper-return-before-compatibility',
        nativeReadOnlyCalls:4,newHooks:false,metadataWritten:false,originalCctReturnChanged:false,
        usedForCompatibility:false,sourceNewCctEquivalenceProven:false,readOnly:true});
    }catch(e){cctVideoCounts.errors++;send({event:'m9-cct-videoexif-read-error',call,sequence:context&&context.sequence,error:String(e),metadataWritten:false,usedForCompatibility:false,readOnly:true});}
  }
  globalThis.nezha28CCTContractObserver={sample:cctContractSample,sampleAfterOriginal:cctVideoSampleAfterOriginal,readForCompatibility:cctContractReadForCompatibility,snapshot:()=>({counts:{...cctContractCounts},videoDebugCounts:{...cctVideoCounts},maximumVideoDebugBytes:42,videoDebugUsedForCompatibility:false,stopped:cctContractStopped,newHooks:false,maximumCalls:2,maximumBytesPerAWB:16,metadataWritten:false}),stop(){cctContractStopped=true;cctContractNative=null;return this.snapshot();}};
  rpc.exports={stop(){return globalThis.nezha28CCTContractObserver.stop();}};
  send({event:'m9-cct-contract-ready',videoDebugDiagnosticAvailable:true,videoDebugMaximumCalls:2,videoDebugUsedForCompatibility:false,newHooks:false,metadataWritten:false,maximumCalls:2,requiresExistingExactGetRealCCTEntryCallback:true,readOnly:true});
}

trialStops.push(["observe_m9_cct_videoexif_trial.js",rpc.exports.stop]);})();
(()=>{
'use strict';
// Trial fallback from each live request's two agreeing original AWB representations.
// New realCCT and old AWB are not proven semantically identical. No metadata writes.
function m9CctCompatibilityCandidate(reading){
  const v=Object.fromEntries(reading.values.map(x=>[x.kind,x])),scalar=v.oldAWBCCT,awb=v.oldAWB;
  if(!v.realCCT||v.realCCT.present||v.realCCT.type!==6||v.realCCT.count!==0)throw new Error('New realCCT not missing');
  if(!scalar||!scalar.present||scalar.type!==1||scalar.count!==1||scalar.typedScalarKind!=='int32'||!Number.isInteger(scalar.typedScalar)||scalar.typedScalar<=0)throw new Error('Old CCT type/count/value');
  if(!awb||!awb.present||awb.type!==0||awb.availableBytes<16||!awb.qcomFirst16||!awb.qcomFirst16.allThreeGainsFinitePositive)throw new Error('Old AWB shape/gains');
  if(awb.qcomFirst16.cctRawU32At0c!==scalar.typedScalar||scalar.rawU32!==scalar.typedScalar)throw new Error('Old CCT/AWB disagree');
  return scalar.typedScalar;
}
if(typeof Process==='undefined')module.exports={candidate:m9CctCompatibilityCandidate};
else{
  if(Process.arch!=='arm64'||Process.pointerSize!==8)throw new Error('arm64 required');
  const counts={requests:0,applied:0,originalSuccessPreserved:0,rejected:0,errors:0,traceSuppressed:0},maxLogs=2;
  let stopped=false,logged=0;
  function report(row){if(logged++<maxLogs)send(row);else counts.traceSuppressed++;}
  function outputGuard(p){
    const canonical=p.and(ptr('0x00ffffffffffffff')),range=Process.findRangeByAddress(canonical);
    if(canonical.isNull()||!canonical.and(ptr(3)).isNull()||!range||!range.protection.includes('r')||!range.protection.includes('w')||range.base.add(range.size).sub(canonical).compare(ptr(4))<0)throw new Error('Writable output4B');
    return p; // Preserve its allocation tag for the actual 4B write.
  }
  function afterOriginal(sharedPair,output,retval,context){
    if(stopped)return;
    if(!context||context.kind!=='cct'||context.callerOffset!==0x9810||!Number.isInteger(context.sequence)||context.sequence<1){counts.rejected++;return;}
    counts.requests++;
    const originalStatus=retval.toInt32();
    if(originalStatus>=0){counts.originalSuccessPreserved++;return;}
    let originalOutput,p,written=false;
    try{
      p=outputGuard(output);originalOutput=p.readU32();
      const reader=globalThis.nezha28CCTContractObserver;if(!reader)throw new Error('Live guarded reader absent');
      const reading=reader.readForCompatibility(sharedPair,context),candidate=m9CctCompatibilityCandidate(reading);
      p.writeU32(candidate);written=true;retval.replace(0);counts.applied++;
      report({event:'m9-cct-compatibility-applied',sequence:context.sequence,thread:context.thread,metadata:reading.metadata,owner:reading.owner,values:reading.values,
        originalStatus,originalOutput,candidate,consumerOutput:p.readU32(),consumerReturn:retval.toInt32(),metadataWritten:false,helperOutputBytesWritten:4,
        sourceNewCctEquivalenceProven:false,basis:'same-request original old AWB scalar and AWB+0xc agree',newHooks:false,trialOnly:true});
    }catch(e){
      counts.errors++;
      let restoreError=null;if(written){try{p.writeU32(originalOutput);retval.replace(originalStatus);}catch(r){restoreError=String(r);}}
      report({event:'m9-cct-compatibility-error',sequence:context.sequence,thread:context.thread,error:String(e),restoreError,originalStatus,originalOutput,metadataWritten:false,originalFailurePreserved:!restoreError,trialOnly:true});
    }
  }
  globalThis.nezha28CCTCompatibilityBridge={afterOriginal,stop(){stopped=true;return {counts:{...counts},stopped,processingLimit:null,maxLogs,trialOnly:true,newHooks:false,metadataWritten:false,sourceNewCctEquivalenceProven:false};}};
  rpc.exports={stop(){return globalThis.nezha28CCTCompatibilityBridge.stop();}};
  send({event:'m9-cct-compatibility-ready',newHooks:false,metadataWritten:false,processingLimit:null,maxLogs,sourceNewCctEquivalenceProven:false,requiresExistingExactSourceHelperOnLeave:true,trialOnly:true});
}

trialStops.push(["bridge_m9_real_cct_trial.js",rpc.exports.stop]);})();
(()=>{
'use strict';
// Read-only exact-entry observations. Never initializes the source wrapper or writes metadata.
const m9MetaRoot='/data/vendor/camera/leica-moment-nezha28/m9-runtime/lib/';
const m9MetaNames=[
  [419,null,'com.xiaomi.camera.statsawb.realCCT'],
  [214,205,'org.quic.camera2.statsconfigs.AWBFrameControlCCT'],
  [213,204,'com.qti.stats.internal.perFrame.frameControl.AWBFrameControl'],
  [157,148,'com.qti.stats.internal.perFrame.frameControl.AECFrameControl'],
  [431,null,'org.quic.camera2.statsconfigs.AWBFrameControl'],
  [435,null,'org.quic.camera2.statsconfigs.AECFrameControl'],
  [178,169,'org.quic.camera.GammaData.OfflineGammaOutput'],
  [428,null,'org.quic.camera.gtminfo.OfflineGTMInfo'],
  [429,null,'org.quic.camera.bpsgtminfo.BPSGTMInfo']
];
function m9MetaCaller(offset,expected){return offset===expected;}
function m9MetaRules(){
  if(!m9MetaCaller(0x9810,0x9810)||m9MetaCaller(0x9814,0x9810)||m9MetaCaller(0x9ae8,0x9ae4))throw new Error('Exact caller');
  if(m9MetaNames.length!==9||new Set(m9MetaNames.map(x=>x[2])).size!==9||m9MetaNames.some(x=>x[0]<0||x[0]>=465||x[1]!==null&&(x[1]<0||x[1]>=400)))throw new Error('Bounded source/target indices');
  return {passed:true,cases:5};
}
if(typeof Process==='undefined')console.log(JSON.stringify(m9MetaRules()));
else{
  m9MetaRules();if(Process.arch!=='arm64'||Process.pointerSize!==8)throw new Error('arm64 required');
  const m9MetaHooks=[],m9MetaBases=new Set(),m9MetaCounts={cct:0,aec:0,errors:0,rejected:0};
  let m9MetaStopped=false,m9MetaLastQuery=null,m9MetaLastEntrySourceWrapper=null;
  function m9MetaHex(p,n){return Array.from(new Uint8Array(p.readByteArray(n)),b=>b.toString(16).padStart(2,'0')).join('');}
  function m9MetaBuildId(m){
    const b=m.base;if(b.readU32()!==0x464c457f||b.add(4).readU8()!==2||b.add(5).readU8()!==1)throw new Error('ELF64LE');
    const off=Number(b.add(32).readU64()),size=b.add(54).readU16(),count=b.add(56).readU16();if(off>4096||size!==56||count>32)throw new Error('ELF headers');
    for(let i=0;i<count;i++){const ph=b.add(off+i*size);if(ph.readU32()!==4)continue;const va=Number(ph.add(16).readU64()),n=Number(ph.add(40).readU64());if(n>4096)throw new Error('ELF notes');
      for(let j=0;j+12<=n;){const p=b.add(va+j),a=p.readU32(),d=p.add(4).readU32(),t=p.add(8).readU32(),next=12+((a+3)&~3)+((d+3)&~3);if(next<12||next>n-j)throw new Error('ELF note size');if(t===3&&a===4&&p.add(12).readU32()===0x00554e47&&d>=8&&d<=32)return m9MetaHex(p.add(16),d);j+=next;}}
    throw new Error('Build ID absent');
  }
  function m9MetaExact(path,id){const found=Process.enumerateModules().filter(m=>m.path===path);if(found.length!==1||m9MetaBuildId(found[0])!==id)throw new Error('Module identity '+path);return found[0];}
  function m9MetaGuard(m,va,hex){if(m9MetaHex(m.base.add(va),hex.length/2)!==hex)throw new Error('Code guard '+va.toString(16));}
  function m9MetaError(stage,e){m9MetaCounts.errors++;send({event:'m9-metadata-read-error',stage,error:String(e),readOnly:true});}
  function m9MetaInstall(m){
    if(m9MetaStopped||m.path!==m9MetaRoot+'libmetadataHelper.so'||m9MetaBases.has(m.base.toString()))return;
    try{
      if(m9MetaBuildId(m)!=='f104c12664f3260b6238fe1901654a59')throw new Error('Source helper identity');
      const st=m9MetaExact(m9MetaRoot+'com.xiaomi.plugin.legendST.so','610bba80296baa57f128bbc721436157');
      const specs=[['cct',0x277dc,0x9810,'3f2303d5ff4301d1fd7b02a9f65703a9'],['aec',0x3be10,0x9ae4,'3f2303d5ff4301d1fd7b02a9f65703a9']];
      for(const spec of specs)m9MetaGuard(m,spec[1],spec[3]);
      const local=[];
      try{for(const [kind,va,caller] of specs)local.push(Interceptor.attach(m.base.add(va),{
        onEnter(args){
          this.m9MetaSelected=false;if(m9MetaStopped)return;
          let returned=this.returnAddress;try{returned=returned.strip();}catch(_){}
          if(!returned.equals(st.base.add(caller))){m9MetaCounts.rejected++;return;}
          const sequence=++m9MetaCounts[kind];if(sequence>16&&!(kind==='cct'&&globalThis.nezha28CCTCompatibilityBridge))return;this.m9MetaReport=sequence<=16;
          this.m9MetaSelected=true;this.m9MetaOutput=args[2];this.m9MetaSequence=sequence;this.m9MetaSharedPair=args[1];this.m9MetaHelperThis=args[0];
          const cctContract=globalThis.nezha28CCTContractObserver;
          if(kind==='cct'&&cctContract&&!globalThis.nezha28CCTCompatibilityBridge)cctContract.sample(args[1],{kind,callerOffset:caller,sequence,thread:this.threadId});
          try{this.m9MetaMetadata=args[1].readPointer().toString();}catch(_){this.m9MetaMetadata=null;}
        },
        onLeave(ret){
          if(!this.m9MetaSelected||m9MetaStopped)return;
          try{
            const output=this.m9MetaOutput,row={event:'m9-source-helper-metadata',kind,sequence:this.m9MetaSequence,thread:this.threadId,metadata:this.m9MetaMetadata,status:ret.toInt32(),output:output.toString(),readOnly:true};
            if(!output.isNull()){
              if(kind==='cct')row.value=output.readU32();
              else if(row.status===0){row.outputHex=m9MetaHex(output,0x78);row.sourceAecOffset60=output.add(0x60).readFloat();row.sourceAecOffset64=output.add(0x64).readFloat();row.sourceAecOffset68=output.add(0x68).readFloat();row.sourceAecOffset6c=output.add(0x6c).readFloat();}
            }
            if(this.m9MetaReport)send(row);
            try{if(this.m9MetaReport)m9MetaLastEntrySourceWrapper={kind,sequence:this.m9MetaSequence,thread:this.threadId,source:m9MetaSourceWrapper(),readAt:'original-helper-return'};}catch(e){m9MetaError('source-wrapper-at-helper-return',e);}
            const cctVideo=globalThis.nezha28CCTContractObserver;
            if(kind==='cct'&&cctVideo&&cctVideo.sampleAfterOriginal)cctVideo.sampleAfterOriginal(this.m9MetaSharedPair,output,{kind,callerOffset:caller,sequence:this.m9MetaSequence,thread:this.threadId,helperThis:this.m9MetaHelperThis,originalStatus:row.status});
            const bridge=globalThis.nezha28CCTCompatibilityBridge;
            if(kind==='cct'&&bridge)bridge.afterOriginal(this.m9MetaSharedPair,output,ret,{kind,callerOffset:caller,sequence:this.m9MetaSequence,thread:this.threadId,helperThis:this.m9MetaHelperThis});
            this.m9MetaSharedPair=null;this.m9MetaHelperThis=null;
          }catch(e){m9MetaError(kind,e);}
        }
      }));}catch(e){for(const h of local)h.detach();throw e;}
      m9MetaHooks.push(...local);m9MetaBases.add(m.base.toString());send({event:'m9-metadata-read-observer-installed',base:m.base.toString(),hooks:specs.map(s=>({kind:s[0],entry:s[1],caller:s[2]})),readOnly:true});
    }catch(e){m9MetaError('install',e);}
  }
  function m9MetaWrapper(m,id,guard,count){
    if(!m)return {loaded:false};if(m9MetaBuildId(m)!==id)throw new Error('Wrapper identity '+m.path);
    const ready=(m.base.add(guard).readU8()&1)!==0;
    return {loaded:true,ready,base:m.base.toString(),path:m.path,values:ready?m9MetaNames.map(row=>{const index=count===465?row[0]:row[1];return {name:row[2],index,id:index===null?null:m.base.add(0x10110+index*4).readU32()};}):[]};
  }
  function m9MetaSourceWrapper(){
    const found=Process.enumerateModules().filter(m=>m.path===m9MetaRoot+'libmetadataHelper.so');if(!found.length)return {loaded:false};
    const helper=m9MetaExact(m9MetaRoot+'libmetadataHelper.so','f104c12664f3260b6238fe1901654a59'),imported=helper.base.add(0x49078).readPointer(),wrapper=Process.findModuleByAddress(imported);
    if(!wrapper||wrapper.path!==m9MetaRoot+'libmetatagwrapper.so'||!imported.equals(wrapper.base.add(0x8448)))throw new Error('Actual helper wrapper import');
    return {...m9MetaWrapper(wrapper,'1e4324525c32df80ae4613d9f2a0210d',0x10858,465),selectedByHelperGot:true,helperGetInstanceImport:imported.toString()};
  }
  function m9MetaQuery(){
      if(m9MetaStopped)throw new Error('Observer stopped');
      const m=m9MetaExact('/odm/lib64/libcom.xiaomi.metadatautils.so','3c38d5e1c4299ddc32bd8cd950c967ff');
      m9MetaGuard(m,0xdfd0,'3f2303d5fd7bbca9f70b00f9f65702a9');
      const query=new NativeFunction(m.base.add(0xdfd0),'int',['pointer','pointer']);
      const rows=m9MetaNames.concat([[null,null,'com.xiaomi.camera.videoDebugInfo.awbCCT']]).map(row=>{const name=Memory.allocUtf8String(row[2]),out=Memory.alloc(4);out.writeU32(0xffffffff);const status=query(name,out);return {name:row[2],status,id:out.readU32()};});
      const targets=Process.enumerateModules().filter(m=>m.path==='/odm/lib64/libmetatagwrapper.so');if(targets.length>1)throw new Error('Target wrapper identity');
      const result={event:'m9-real-tag-query',queryScope:'global-vendor-ID-registry; request-item-presence-is-separate',rows,source:m9MetaSourceWrapper(),target:m9MetaWrapper(targets[0],'f464469f886ea28cbaa9b888f8358bc1',0x10758,400),readOnly:true,sourceWrapperInitializedByProbe:false,metadataWritten:false};
      m9MetaLastQuery=result;send(result);return result;
  }
  rpc.exports={query:m9MetaQuery,
    stop(){m9MetaStopped=true;m9MetaObserver.detach();for(const h of m9MetaHooks)h.detach();m9MetaHooks.length=0;return {counts:m9MetaCounts,installedBases:Array.from(m9MetaBases),finalQuery:m9MetaLastQuery,finalQuerySource:'cached-successful-explicit-query',lastEntrySourceWrapper:m9MetaLastEntrySourceWrapper,stopNativeQueryPerformed:false,readOnly:true,metadataWritten:false};}
  };
  const m9MetaObserver=Process.attachModuleObserver({onAdded(m){
    if(m.path===m9MetaRoot+'libmetadataHelper.so')setImmediate(()=>m9MetaInstall(m));
    else if(m.path===m9MetaRoot+'com.xiaomi.plugin.legendST.so')setImmediate(()=>{try{m9MetaInstall(m9MetaExact(m9MetaRoot+'libmetadataHelper.so','f104c12664f3260b6238fe1901654a59'));}catch(e){m9MetaError('plugin-loaded',e);}});
  }});
  send({event:'m9-metadata-read-trial-ready',rules:m9MetaRules(),readOnly:true,requiresExplicitQuery:true});
}

trialStops.push(["observe_m9_metadata_videoexif_registry_trial.js",rpc.exports.stop]);metadataQuery=rpc.exports.query;})();
(()=>{
'use strict';
// Read-only original target DSAC observation. No scheduler, metadata or result changes.
// Keep every listener strongly owned until the runner restarts its owned provider.
const dsacPolicySpec={
  path:'/odm/lib64/libcom.xiaomi.dsac.so',
  artifactRole:'actual-target-original-dsac',
  buildId:'40ab715c7206a88f670fd4fba06560d1',
  sha256:'2119ec580b51ea3f300dbfc53eae4a29292bd99d3bf159f1f5deab8e3d075052',
  detailLimitPerEntry:16,
  entries:[
    {kind:'mask',va:0xf8088,head:'3f2303d5fd7bbaa9fc6f01a9fa6702a9'},
    {kind:'algoDelay',va:0xfd524,head:'3f2303d5ff0303d1fd7b06a9fc6f07a9'},
    {kind:'storageDelay',va:0xfebd8,head:'3f2303d5ff8302d1fd7b05a9f93300f9'},
    {kind:'timer',va:0x80a24,head:'3f2303d5ffc301d1fd7b04a9f65705a9'},
    {kind:'loading',va:0x855e8,head:'3f2303d5fd7bbaa9fc6f01a9fa6702a9'},
    {kind:'cancel',va:0x801c0,head:'3f2303d5fd7bbea9f44f01a9fd030091'}
  ]
};
function dsacPolicyEntryFields(kind,args,r){
  const self=args[0],values={self:self.toString()};let policyRef=null;
  if(kind==='mask'){
    const p=r.check(args[1],0x2c,8);
    values.support={address:p.toString(),algoIdU32:r.u32(p),rawFlag4:r.u8(p.add(4)),rawFlag5:r.u8(p.add(5)),
      frameIdRawU64:r.u64(p.add(8)),metadataAddress:r.pointer(p.add(0x18)).toString(),
      sceneTypeU32:r.u32(p.add(0x24)),operationU32:r.u32(p.add(0x28))};
  }else if(kind==='algoDelay')values.maskU32=args[1].toUInt32();
  else if(kind==='storageDelay'||kind==='timer'){
    policyRef=r.check(args[1],4,4);values.policyBeforeRawU32=r.u32(policyRef);
  }
  if(kind==='timer'||kind==='cancel'||kind==='loading'){
    r.check(self,0x11c,8);
    values.loadingState={delayStateRawU32:r.u32(self.add(0x118)),cameraTopRawU8:r.u8(self.add(0x10c))};
  }
  if(kind==='loading'){
    const shared=r.check(args[1],16,8),task=r.pointer(shared);r.check(task,0xcc,8);
    values.task={sharedPtrAddress:shared.toString(),address:task.toString(),taskIdRawU64:r.u64(task.add(0xa8)),storageCategoryRawU32:r.u32(task.add(0xc8))};
  }
  return {values,policyRef};
}
function dsacPolicyReturnFields(kind,ret,policyRef,r){
  const values={};
  if(kind==='mask')values.maskU32=ret.toUInt32();
  else if(kind==='algoDelay')values.originalBool=!!(ret.toUInt32()&1);
  else if(kind==='storageDelay'){
    values.delayReturnRaw=ret.toString();const numeric=Number(values.delayReturnRaw);
    if(Number.isSafeInteger(numeric)&&numeric>=0)values.delayReturnUnsigned=numeric;
  }
  if(policyRef)values.policyAfterRawU32=r.u32(r.check(policyRef,4,4));
  return values;
}
function dsacPolicyStopState(state){
  state.stopped=true;
  return {stopped:true,readOnly:true,counts:JSON.parse(JSON.stringify(state.counts)),retainedListeners:state.hooks.length,
    detachRequested:0,fullyDetached:state.hooks.length===0,requiresProviderRestartBeforeScriptUnload:true,
    restoration:'provider-restart',stopNativeReads:false,stopNativeCalls:false,schedulerChanged:false,metadataWritten:false};
}
if(typeof Process==='undefined'){
  if(typeof module!=='undefined')module.exports={spec:dsacPolicySpec,entryFields:dsacPolicyEntryFields,returnFields:dsacPolicyReturnFields,stopState:dsacPolicyStopState};
}else{
  if(Process.arch!=='arm64'||Process.pointerSize!==8)throw new Error('arm64 required');
  const state={stopped:false,hooks:[],counts:{installedCopies:0,removedCopies:0,reusedBaseRejected:0,errors:0,activeCalls:0,entries:{}}};
  for(const e of dsacPolicySpec.entries)state.counts.entries[e.kind]={calls:0,returns:0,details:0,readErrors:0};
  const bases=new Set(),timers=new Set();let sequence=0;
  function untag(p){return p.and(ptr('0x00ffffffffffffff'));}
  function check(p,n,alignment=1){
    if(!Number.isSafeInteger(n)||n<0||n>4096)throw new Error('Read size bound');
    const address=untag(p);if(address.isNull()||!address.and(ptr(alignment-1)).isNull())throw new Error('Null/misaligned address');
    const range=Process.findRangeByAddress(address);
    if(!range||!range.protection.includes('r')||address.compare(range.base)<0||address.add(n).compare(range.base.add(range.size))>0)throw new Error('Unreadable span');
    return p;
  }
  const reader={check,u32:p=>p.readU32(),u8:p=>p.readU8(),pointer:p=>p.readPointer(),u64:p=>p.readU64().toString()};
  function bytes(p,n){return new Uint8Array(check(p,n).readByteArray(n));}
  function hex(p,n){return Array.from(bytes(p,n),x=>x.toString(16).padStart(2,'0')).join('');}
  function buildId(m){
    const b=check(m.base,64,8);if(b.readU32()!==0x464c457f||b.add(4).readU8()!==2||b.add(5).readU8()!==1)throw new Error('ELF64LE');
    const off=Number(b.add(32).readU64()),size=b.add(54).readU16(),count=b.add(56).readU16();
    if(!Number.isSafeInteger(off)||off<0||off>4096||size!==56||count>32)throw new Error('ELF header bound');
    for(let i=0;i<count;i++){
      const ph=check(b.add(off+i*size),56,8);if(ph.readU32()!==4)continue;
      const va=Number(ph.add(16).readU64()),n=Number(ph.add(40).readU64());
      if(!Number.isSafeInteger(va)||va<0||va>m.size||!Number.isSafeInteger(n)||n<0||n>4096)throw new Error('ELF note bound');
      const notes=check(b.add(va),n,4);
      for(let j=0;j+12<=n;){const p=notes.add(j),a=p.readU32(),d=p.add(4).readU32(),t=p.add(8).readU32(),next=12+((a+3)&~3)+((d+3)&~3);
        if(next<12||next>n-j)throw new Error('ELF note size');
        if(t===3&&a===4&&p.add(12).readU32()===0x00554e47&&d>=8&&d<=32)return hex(p.add(16),d);j+=next;
      }
    }throw new Error('Build ID absent');
  }
  function reportError(stage,e){state.counts.errors++;if(state.counts.errors<=8)send({event:'dsac-policy-observer-error',stage,error:String(e),readOnly:true});}
  function install(m){
    if(state.stopped||m.path!==dsacPolicySpec.path)return;
    const key=m.base.toString();if(bases.has(key)){state.counts.reusedBaseRejected++;return;}
    try{
      const current=Process.findModuleByAddress(m.base);if(!current||current.path!==m.path||!current.base.equals(m.base))throw new Error('Current module identity');
      if(buildId(m)!==dsacPolicySpec.buildId)throw new Error('Actual target DSAC Build ID');
      for(const e of dsacPolicySpec.entries){
        const entry=m.base.add(e.va),range=Process.findRangeByAddress(entry);
        if(!range||!range.protection.includes('x')||entry.add(16).compare(range.base.add(range.size))>0||hex(entry,16)!==e.head)throw new Error('Whole-entry guard '+e.kind);
      }
      bases.add(key);
      for(const entry of dsacPolicySpec.entries){
        const listener=Interceptor.attach(m.base.add(entry.va),{
          onEnter(args){
            this.dsacCounted=false;this.dsacDetail=null;this.dsacPolicyRef=null;if(state.stopped)return;
            const count=state.counts.entries[entry.kind];count.calls++;state.counts.activeCalls++;this.dsacCounted=true;
            if(count.details>=dsacPolicySpec.detailLimitPerEntry)return;
            count.details++;
            try{
              const sample=dsacPolicyEntryFields(entry.kind,args,reader);this.dsacPolicyRef=sample.policyRef;
              this.dsacDetail={kind:entry.kind,id:++sequence,thread:this.threadId,moduleBase:key,callerRaw:this.returnAddress.toString(),
                timeUnixMs:Date.now(),...sample.values};
              send({event:'dsac-policy-original-enter',...this.dsacDetail,readOnly:true});
            }catch(e){count.readErrors++;reportError('enter-'+entry.kind,e);}
          },
          onLeave(ret){
            if(!this.dsacCounted)return;
            const count=state.counts.entries[entry.kind];count.returns++;state.counts.activeCalls--;
            try{
              if(state.stopped||!this.dsacDetail)return;
              const result=dsacPolicyReturnFields(entry.kind,ret,this.dsacPolicyRef,reader),finishedUnixMs=Date.now();
              send({event:'dsac-policy-original-return',...this.dsacDetail,...result,finishedUnixMs,elapsedMs:finishedUnixMs-this.dsacDetail.timeUnixMs,readOnly:true,
                schedulerChanged:false,metadataWritten:false,argumentsChanged:false,returnChanged:false});
            }catch(e){count.readErrors++;reportError('leave-'+entry.kind,e);}
            finally{this.dsacPolicyRef=null;this.dsacDetail=null;}
          }
        });
        state.hooks.push({base:key,path:m.path,kind:entry.kind,entry:m.base.add(entry.va),listener});
      }
      state.counts.installedCopies++;
      send({event:'dsac-policy-original-ready',path:m.path,base:key,buildId:dsacPolicySpec.buildId,artifactRole:dsacPolicySpec.artifactRole,
        actualFileSha256:dsacPolicySpec.sha256,entries:dsacPolicySpec.entries,detailLimitPerEntry:dsacPolicySpec.detailLimitPerEntry,
        readonlyFields:{supportSceneType:'policy operation classification; distinct from task storage category',frameIdRawU64:'raw identifier; no guessed low/high split',taskIdRawU64:'raw identifier; no guessed equality with SupportInfo frame ID'},
        readOnly:true,nativeCalls:false,metadataWritten:false,schedulerChanged:false});
    }catch(e){reportError('install',e);}
  }
  const watcher=Process.attachModuleObserver({onAdded(m){if(state.stopped||m.path!==dsacPolicySpec.path)return;
    const timer=setTimeout(()=>{timers.delete(timer);if(!state.stopped)install(m);},100);timers.add(timer);
  },onRemoved(m){if(state.stopped||m.path!==dsacPolicySpec.path)return;state.counts.removedCopies++;
    send({event:'dsac-policy-original-removed',base:m.base.toString(),path:m.path,listenersRetainedUntilProviderRestart:true,readOnly:true});
  }});
  globalThis.nezha28DSACPolicyObserver={snapshot:()=>({readOnly:true,stopped:state.stopped,counts:JSON.parse(JSON.stringify(state.counts)),bases:Array.from(bases)}),
    stop(){if(!state.stopped){state.stopped=true;watcher.detach();for(const timer of timers)clearTimeout(timer);timers.clear();}return dsacPolicyStopState(state);}};
  rpc.exports={stop(){return globalThis.nezha28DSACPolicyObserver.stop();}};
  send({event:'dsac-policy-observer-ready',waitsForActualTarget:true,newGlobalHooks:false,nativeCalls:false,metadataWritten:false,schedulerChanged:false,readOnly:true});
}

trialStops.push(["observe_dsac_policy_trial.js",()=>globalThis.nezha28DSACPolicyObserver.stop()]);})();


(()=>{
'use strict';
// One explicit read-only snapshot of original static registry; no hook, native call or heap scan.
const sensorTuningRegistrySpec={path:'/odm/lib64/hw/camera.qcom.core.so',buildId:'77dc5f7f3a0798b5705cdd2e57092d86',
  sha256:'821f643b84d3a37e102de68905dc29ca2fe099bfaf73b2e9c1a7573f7117a497',instanceVa:0x1734e60,guardVa:0x1735b20,
  sensorLimit:32,tuningLimit:64,nameBytes:256,entries:[
    {symbol:'_ZN4CamX17SensorHwInterface11GetInstanceEv',va:0x1314850,head:'3f2303d5fd7bbea9f30b00f9fd030091'},
    {symbol:'_ZN4CamX17SensorHwInterface20GetTuningDataManagerEj',va:0x1315d10,head:'5f2403d5080040f909a141b93f01016b'},
    {symbol:'_ZNK4CamX17SensorHwInterface24GetImageSensorModuleDataEj',va:0x13162f0,head:'5f2403d5080040f909d941b93f01016b'},
    {symbol:'_ZN4CamX17TuningDataManager12GetChromatixEv',va:0x15f1570,head:'5f2403d5088040f9680000b4000140f9'},
    {symbol:'_ZN4CamX17TuningDataManager13GetModuleNameEv',va:0x15f1ab0,head:'5f2403d5c0035fd6'}]};
function sensorTuningRegistryName(p,r){
  const bytes=r.bytes(r.check(p,sensorTuningRegistrySpec.nameBytes),sensorTuningRegistrySpec.nameBytes),n=bytes.indexOf(0);
  if(n<0)throw new Error('Stored module name NUL bound');
  return n===0?'':r.utf8(r.check(p,n),n);
}
function sensorTuningRegistryRead(base,r){
  const guard=base.add(sensorTuningRegistrySpec.guardVa),instance=base.add(sensorTuningRegistrySpec.instanceVa);
  if((r.u8(r.check(guard,1))&1)===0)throw new Error('Original singleton not constructed');
  const backing=r.pointer(r.check(instance,8,8));r.check(backing,0x1f0,8);
  const tuningCount=r.u32(backing.add(0x1a0)),sensorCount=r.u32(backing.add(0x1d8));
  if(sensorCount<1||sensorCount>sensorTuningRegistrySpec.sensorLimit||tuningCount<sensorCount||tuningCount>sensorTuningRegistrySpec.tuningLimit)throw new Error('Registry count bound');
  const tuningTable=r.pointer(backing.add(0x1e0)),sensorTable=r.pointer(backing.add(0x1e8));
  r.check(tuningTable,sensorCount*8,8);r.check(sensorTable,sensorCount*8,8);const rows=[];
  for(let index=0;index<sensorCount;index++){
    const manager=r.pointer(tuningTable.add(index*8)),sensorInfo=r.pointer(sensorTable.add(index*8));
    const row={index,manager:manager.toString(),sensorInfo:sensorInfo.toString()};
    try{
      const moduleData=r.pointer(r.check(sensorInfo,8,8)),state=r.pointer(r.check(manager,0x108,8).add(0x100));
      const tree=state.isNull()?state:r.pointer(r.check(state,8,8));
      row.sensorModuleData=moduleData.toString();row.managerState=state.toString();row.tree=tree.toString();row.nullTree=tree.isNull();
      row.storedModuleName=sensorTuningRegistryName(manager,r);row.absolutePath=row.storedModuleName.startsWith('/');
      const currentState=r.pointer(manager.add(0x100)),currentTree=currentState.isNull()?currentState:r.pointer(r.check(currentState,8,8));
      row.stablePointers=r.pointer(tuningTable.add(index*8)).equals(manager)&&r.pointer(sensorTable.add(index*8)).equals(sensorInfo)&&currentState.equals(state)&&currentTree.equals(tree);
      if(!row.stablePointers)throw new Error('Registry row changed during snapshot');
    }catch(e){row.error=String(e);}rows.push(row);
  }
  const stable=r.pointer(instance).equals(backing)&&r.u32(backing.add(0x1a0))===tuningCount&&r.u32(backing.add(0x1d8))===sensorCount&&
    r.pointer(backing.add(0x1e0)).equals(tuningTable)&&r.pointer(backing.add(0x1e8)).equals(sensorTable);
  if(!stable)throw new Error('Registry changed during snapshot');
  return {instance:instance.toString(),backing:backing.toString(),tuningTable:tuningTable.toString(),sensorTable:sensorTable.toString(),
    tuningCount,sensorCount,stableRegistry:true,rows,readOnly:true,nativeCalls:false,metadataWritten:false,heapScanned:false,
    fileHashesChecked:false,loadCallsObserved:false,physicalRolesInferred:false};
}
if(typeof Process==='undefined'){
  if(typeof module!=='undefined')module.exports={spec:sensorTuningRegistrySpec,read:sensorTuningRegistryRead,name:sensorTuningRegistryName};
}else{
  if(Process.arch!=='arm64'||Process.pointerSize!==8)throw new Error('arm64 required');
  function check(p,n,alignment=1){
    if(!Number.isSafeInteger(n)||n<0||n>4096)throw new Error('Read size bound');
    const a=p.and(ptr('0x00ffffffffffffff'));if(a.isNull()||!a.and(ptr(alignment-1)).isNull())throw new Error('Null/misaligned address');
    const range=Process.findRangeByAddress(a);if(!range||!range.protection.includes('r')||a.compare(range.base)<0||a.add(n).compare(range.base.add(range.size))>0)throw new Error('Unreadable span');return p;
  }
  function hex(p,n){return Array.from(new Uint8Array(check(p,n).readByteArray(n)),x=>x.toString(16).padStart(2,'0')).join('');}
  function buildId(m){
    const b=check(m.base,64,8);if(b.readU32()!==0x464c457f||b.add(4).readU8()!==2||b.add(5).readU8()!==1)throw new Error('ELF64LE');
    const off=Number(b.add(32).readU64()),size=b.add(54).readU16(),count=b.add(56).readU16();
    if(!Number.isSafeInteger(off)||off<0||off>4096||size!==56||count>32)throw new Error('ELF header bound');
    for(let i=0;i<count;i++){
      const ph=check(b.add(off+56*i),56,8);if(ph.readU32()!==4)continue;
      const va=Number(ph.add(16).readU64()),n=Number(ph.add(40).readU64());
      if(!Number.isSafeInteger(va)||va<0||va>m.size||!Number.isSafeInteger(n)||n<0||n>4096)throw new Error('ELF note bound');
      const notes=check(b.add(va),n,4);for(let j=0;j+12<=n;){const p=notes.add(j),a=p.readU32(),d=p.add(4).readU32(),t=p.add(8).readU32(),next=12+((a+3)&~3)+((d+3)&~3);
        if(next<12||next>n-j)throw new Error('ELF note size');if(t===3&&a===4&&p.add(12).readU32()===0x00554e47&&d>=8&&d<=32)return hex(p.add(16),d);j+=next;}
    }throw new Error('Build ID absent');
  }
  const core=Process.getModuleByName('camera.qcom.core.so');
  if(core.path!==sensorTuningRegistrySpec.path||buildId(core)!==sensorTuningRegistrySpec.buildId)throw new Error('Exact target identity');
  for(const e of sensorTuningRegistrySpec.entries){const p=core.getExportByName(e.symbol),range=Process.findRangeByAddress(p);
    if(!p.equals(core.base.add(e.va))||!range||!range.protection.includes('x')||hex(p,e.head.length/2)!==e.head)throw new Error('Original export guard '+e.symbol);}
  const reader={check,pointer:p=>p.readPointer(),u8:p=>p.readU8(),u32:p=>p.readU32(),bytes:(p,n)=>new Uint8Array(p.readByteArray(n)),utf8:(p,n)=>p.readUtf8String(n)};
  function snapshot(){const result=sensorTuningRegistryRead(core.base,reader);send({event:'sensor-tuning-registry-snapshot',...result});return result;}
  globalThis.nezha28SensorTuningRegistry={snapshot};rpc.exports={snapshot};
  send({event:'sensor-tuning-registry-ready',spec:sensorTuningRegistrySpec,readOnly:true,nativeCalls:false,hooks:0,
    limits:['Explicit snapshot only; original singleton must already exist; no initialization is invoked.',
      'Only accepted sensorCount rows; same index is original Probe association, not a zoom/role inference.',
      'Stored name comes from original successful filename parse copy; file hash and observed query-tree equality still require external evidence.',
      'Concurrent free/remap limitations remain; stop provider activity before unloading/restarting.']});
}

const registryTimers=[1000,15000,60000].map(delay=>setTimeout(()=>{try{globalThis.nezha28SensorTuningRegistry.snapshot();}catch(e){send({event:'sensor-tuning-registry-snapshot-error',delay,error:String(e)});}},delay));
trialStops.push(['probe_sensor_tuning_registry_trial.js',()=>{registryTimers.forEach(clearTimeout);return {readOnly:true,hooks:0};}]);
})();



'use strict';
// Route only these two private import slots through the already verified M9 namespace.
globalThis.armRawMetadataHelper=function(ext,directory,original){
 const cell=Memory.alloc(Process.pointerSize);cell.writePointer(ext);
 const path=Memory.allocUtf8String(directory+'/libmetadataHelper.so');
 const pathCell=Memory.alloc(Process.pointerSize);pathCell.writePointer(path);
 const code=new CModule(`
 extern void *raw_namespace; extern const char *raw_path;
 extern void *raw_ext_load(const char*,int,const void*);
 extern void *raw_caller_load(const char*,int,const void*);
 static int same(const char*a,const char*b){if(!a)return 0;while(*a&&*a==*b){a++;b++;}return *a==*b;}
 void *raw_dlopen(const char*p,int flags){
  if(same(p,"/odm/lib64/libmetadataHelper.so")||same(p,"/vendor/lib64/libmetadataHelper.so"))
   return raw_ext_load(raw_path,flags,raw_namespace);
  return raw_caller_load(p,flags,__builtin_return_address(0));
 }
 `,{raw_namespace:cell,raw_path:pathCell,
 raw_ext_load:Module.getGlobalExportByName('android_dlopen_ext'),raw_caller_load:Module.getGlobalExportByName('__loader_dlopen')});
 const root='/data/vendor/camera/leica-moment-nezha28/raw-original-100/';
 for(const [name,offset] of [['libaispalgoprocessor.so',0x89590],['com.xiaomi.plugin.mialgoallinone.so',0x71668]]){
  const m=Process.enumerateModules().find(m=>m.path===root+name),got=m.base.add(offset);
  if(!got.readPointer().equals(original))throw Error('RAW dlopen import guard');
  const page=got.and(ptr(-Process.pageSize)),range=Process.findRangeByAddress(got);
  if(!Memory.protect(page,Process.pageSize,'rw-'))throw Error('RAW import writable');
  got.writePointer(code.raw_dlopen);
  if(!Memory.protect(page,Process.pageSize,range.protection))throw Error('RAW import protection restore');
 }
 globalThis.rawHelperShim={code,cell,path,pathCell,ext};
 send({event:'raw-helper-namespace-ready',helper:directory+'/libmetadataHelper.so',globalDlopenChanged:false});
};
// Nezha owns shared_ptr<void>; the target engine owns only the raw pointer.
// Keep one original owner until the target's matching process-destroy callback.
(function(){
 const writeLog=new NativeFunction(Module.getGlobalExportByName('__android_log_write'),'int',['int','pointer','pointer']);
 const tag=Memory.allocUtf8String('LeicaRawABI');
 function diagnostic(event){writeLog(4,tag,Memory.allocUtf8String(JSON.stringify(event)));}
 const asd=Process.enumerateModules().find(m=>m.path==='/data/vendor/camera/leica-moment-nezha28/official-asd/lib/com.xiaomi.plugin.asd.so');
 const adapter=Process.getModuleByName('libmicamera_adapter.so');let rejectedTof=0;
 Interceptor.attach(adapter.getExportByName('_ZN7adapter18QcomPrivInfoHolder20getMultiPointTofDataEPKc'),{
  onEnter(){if(this.returnAddress.equals(asd.base.add(0x56bac)))this.vector=this.context.x8;},
  onLeave(){
   if(!this.vector)return;
   const begin=this.vector.readPointer(),end=this.vector.add(8).readPointer();if(begin.equals(end))return;
   const bytes=Number(end.sub(begin).toString());
   if(bytes!==0x430)throw Error('Unexpected target TOF record count');
   const width=begin.add(0x10).readU16(),height=begin.add(0x12).readU16();
   // The 128 packed samples occupy 0x16..0x115; 0x118 is status.
   // Invalid hardware data must take the original no-data path, not overrun ASDData.
   if(width*height>128){
    this.vector.add(8).writePointer(begin);rejectedTof++;
    if(rejectedTof<=3)diagnostic({event:'invalid-tof-rejected',width,height,bytes,rejectedTof});
   }
  }
 });
 const aisp=Process.enumerateModules().find(m=>m.path==='/data/vendor/camera/leica-moment-nezha28/raw-original-100/libmialgo_aisp.so');
 const config=aisp.base.add(0x1edf5),configPage=config.and(ptr(-Process.pageSize)),configProtection=Process.findRangeByAddress(config).protection;
 if(config.readCString()!=='/odm/etc/camera/aisp.json')throw Error('Original AISP config path guard');
 if(configProtection.includes('x'))Memory.patchCode(config,24,p=>p.writeUtf8String('/data/vendor/lc/aisp.json'));
 else{
  if(!Memory.protect(configPage,Process.pageSize,'rw-'))throw Error('AISP config protection');
  try{config.writeUtf8String('/data/vendor/lc/aisp.json');}finally{if(!Memory.protect(configPage,Process.pageSize,configProtection))throw Error('AISP config protection restore');}
 }
 const processor=Process.enumerateModules().find(m=>m.path==='/data/vendor/camera/leica-moment-nezha28/raw-original-100/libaispalgoprocessor.so');
 const parser=Process.enumerateModules().find(m=>m.path==='/data/vendor/camera/leica-moment-nezha28/raw-original-100/tele-sensor/libcom.xiaomi.debug.so');
 for(const [offset,symbol] of [[0x89380,'_ZN7midebug15MiaInternalProp11getInstanceEv'],[0x89388,'_ZN7midebug15MiaInternalProp6getIntENS_11SettingMaskE']]){
  if(!parser||!processor.base.add(offset).readPointer().equals(parser.getExportByName(symbol)))throw Error('Original RAW sensor parser binding');
 }
 diagnostic({event:'original-sensor-parser-bound',path:parser.path,config:'/odm/etc/camera/xiaomi/aispsensormodesettings.json'});
 // Observe before libc++ unwinding; frame pointers avoid the interceptor trampoline.
 Interceptor.attach(processor.base.add(0x574ac),{onEnter(){
  const frames=[];let fp=this.context.fp;
  for(let i=0;i<12;i++){try{const pc=fp.add(8).readPointer().strip('ib'),m=Process.findModuleByAddress(pc);frames.push(m?m.path+'+'+pc.sub(m.base):pc.toString());const next=fp.readPointer();if(next.compare(fp)<=0||next.sub(fp).toUInt32()>0x100000)break;fp=next;}catch(_){break;}}
  diagnostic({event:'processor-length-error',caller:this.returnAddress.strip().sub(processor.base).toString(),frames});
 }});
 const throws=new Set();
 for(const lib of Process.enumerateModules().filter(m=>m.name.includes('libc++'))){
  const entry=lib.findExportByName('__cxa_throw');if(!entry||throws.has(entry.toString()))continue;throws.add(entry.toString());
  Interceptor.attach(entry,{onEnter(args){
   const frames=Thread.backtrace(this.context,Backtracer.FUZZY).slice(0,24).map(p=>{const a=p.strip(),m=Process.findModuleByAddress(a);return m?m.path+'+'+a.sub(m.base):a.toString();});
   let type='unknown';try{type=args[1].add(8).readPointer().readCString();}catch(_){}
   diagnostic({event:'native-throw',type,frames});
  }});
 }
 const path='/data/vendor/camera/leica-moment-nezha28/raw-original-100/com.xiaomi.plugin.mialgoallinone.so';
 const m=Process.enumerateModules().find(m=>m.path===path);
 if(!m)throw Error('Original AllinOne absent');
 const hex=(p,n)=>Array.from(new Uint8Array(p.readByteArray(n)),b=>b.toString(16).padStart(2,'0')).join('');
 function guard(va,head){const p=m.base.add(va);if(hex(p,16)!==head)throw Error('RAW lifetime entry guard');return p;}
 const prepare=guard(0x45044,'3f2303d5ffc301d1fd7b03a9f85f04a9');
 const destroy=guard(0x452ec,'3f2303d5ffc301d1fd7b03a9f72300f9');
 const release=new NativeFunction(guard(0x259a4,'3f2303d5fd7bbea9f30b00f9fd030091'),'void',['pointer']);
 const engine=Process.getModuleByName('libmialgoengine.so'),owners=new Map();
 let created=0,released=0,errors=0;
 const fromEngine=p=>p.compare(engine.base)>=0&&p.compare(engine.base.add(engine.size))<0;
 // customizeOutExtend gained the same owner word (target 0x98 -> source 0xa0).
 Interceptor.attach(guard(0x43ae8,'3f2303d5ff8304d1fd7b0ca9fc6f0da9'),{
  onEnter(args){
   if(!fromEngine(this.returnAddress))return;
   this.extend=Memory.alloc(0xa0);this.extend.writeByteArray(new Uint8Array(0xa0));
   Memory.copy(this.extend,args[4],0x98);args[4]=this.extend;
  },onLeave(){this.extend=null;}
 });
 Interceptor.attach(prepare,{
  onEnter(args){
   if(!fromEngine(this.returnAddress))return;
   this.original=args[1];
   if(!this.original.add(0x40).readPointer().isNull())throw Error('Nonempty target private output');
   this.shadow=Memory.alloc(0x50);this.shadow.writeByteArray(new Uint8Array(0x50));
   Memory.copy(this.shadow,this.original,0x40);args[1]=this.shadow;
  },
  onLeave(ret){
   if(!this.shadow)return;
   const pair=this.shadow.add(0x40),value=pair.readPointer(),owner=pair.add(8).readPointer();
   if(ret.toInt32()!==0){if(!owner.isNull())release(pair);return;}
   if(value.isNull()||owner.isNull()||owners.has(value.toString())){errors++;throw Error('Invalid source private owner');}
   owners.set(value.toString(),this.shadow);this.original.add(0x40).writePointer(value);created++;
   diagnostic({event:'raw-private-created',pointer:value.toString(),created,live:owners.size});
  }
 });
 Interceptor.attach(destroy,{
  onEnter(args){
   if(!fromEngine(this.returnAddress))return;
   this.original=args[1];const value=this.original.add(0x40).readPointer();
   this.key=value.toString();this.shadow=owners.get(this.key);
   if(!this.shadow){errors++;throw Error('Unowned RAW private destroy');}
   args[1]=this.shadow.add(0x40);
  },
  onLeave(){
   if(!this.shadow)return;
   release(this.shadow.add(0x40));owners.delete(this.key);this.original.add(0x40).writePointer(ptr(0));released++;
   diagnostic({event:'raw-private-released',released,live:owners.size});
  }
 });
 for(const [name,va] of [['SetLegendMeta',0x3a360],['processAlgo',0x2fc84]])Interceptor.attach(m.base.add(va),{
  onEnter(){diagnostic({event:'original-raw-execution',name});}
 });
 send({event:'raw-lifetime-ready',sourcePrepareBytes:0x50,targetPrepareBytes:0x48,algorithmChanged:false});
})();

// BEGIN LEGEND_SHARED_EXIF_380
(function (root, factory) {
  'use strict';
  const api = factory();
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  if (typeof Process !== 'undefined') root.legendBokehSharedExif380 = api.runtimeApi();
})(globalThis, function () {
  'use strict';

  const MAX_ENTRIES = 128;
  const MAX_TOTAL_ENTRY_BYTES = 65533;
  const LEGEND_TAG = 34992;
  const LEGEND_KEY = 'com.xiaomi.sessionparams.legendMode';
  const PAC_AUTH_BYTES = [0x5f, 0x24, 0x03, 0xd5, 0x20, 0x10, 0xc1, 0xda, 0xc0, 0x03, 0x5f, 0xd6];
  const AT_HWCAP = 16;
  const HWCAP_PACA = 0x40000000;

  function fail(message) { throw new Error(message); }

  function untag(pointer) { return pointer.and(ptr('0x00ffffffffffffff')); }

  function sameAddress(left, right) { return untag(left).equals(untag(right)); }

  function checkPointer(pointer, length, alignment, writable) {
    if (!pointer) fail('missing pointer');
    const clean = untag(pointer);
    if (clean.isNull()) fail('null pointer');
    if (alignment > 1 && !clean.and(ptr(alignment - 1)).isNull()) fail('pointer alignment');
    if (!Number.isSafeInteger(length) || length < 0) fail('pointer length');
    const range = Process.findRangeByAddress(clean);
    if (!range || !range.protection.includes('r') || writable && !range.protection.includes('w')) fail('pointer permission');
    if (clean.compare(range.base) < 0 || clean.add(length).compare(range.base.add(range.size)) > 0) fail('pointer range');
    return pointer;
  }

  function pointerHex(pointer) {
    const clean = untag(pointer);
    const text = clean.toString().toLowerCase().replace(/^0x/, '');
    return text.padStart(Process.pointerSize * 2, '0');
  }

  function pointerForms(pointer) {
    if (!pointer || typeof pointer.toString !== 'function') return { raw: null, strip: null, canonical48: null };
    try {
      const stripped = typeof pointer.strip === 'function' ? pointer.strip() : pointer;
      const canonical48 = untag(stripped).and(ptr('0x0000ffffffffffff'));
      return { raw: pointer.toString(), strip: stripped.toString(), canonical48: canonical48.toString() };
    } catch (error) {
      return { raw: String(pointer), stripError: String(error && error.message || error) };
    }
  }

  function spanStatus(pointer, length, alignment) {
    try {
      checkPointer(pointer, length, alignment || 1, false);
      return { readable: true, length };
    } catch (error) {
      return { readable: false, length, reason: String(error && error.message || error) };
    }
  }

  function earlyProbe(context, expectedCaller, hookReturnAddress, auth) {
    const sp = context && context.sp;
    const result = {
      sourcePath: '/data/vendor/camera/leica-moment-nezha28/raw-original-100/com.xiaomi.plugin.jpegrAggr.so',
      siteOffset: '0x18aa8', expectedCallerOffset: '0x1e38c',
      expectedCaller: pointerForms(expectedCaller), hookReturnAddress: pointerForms(hookReturnAddress),
      registers: {}, savedLR: null, authenticatedLR: null, authModifier: null,
      authError: auth && auth.error || null, callerMatches: false
    };
    for (const name of ['sp', 'fp', 'x21', 'x22', 'x24']) result.registers[name] = pointerForms(context && context[name]);
    result.stackReadSpan = spanStatus(sp, 0x60, 16);
    if (!result.stackReadSpan.readable) return result;
    const savedLRPointer = sp.add(0x58);
    result.savedLRReadSpan = spanStatus(savedLRPointer, 8, 8);
    if (result.savedLRReadSpan.readable) {
      try {
        const savedLR = savedLRPointer.readPointer();
        result.savedLR = pointerForms(savedLR);
        if (auth && auth.value) {
          result.authenticatedLR = pointerForms(auth.value);
          result.authModifier = pointerForms(sp.add(0xb0));
          result.callerMatches = auth.value.equals(expectedCaller);
        }
      } catch (error) {
        result.savedLRReadSpan = { readable: false, length: 8, reason: String(error && error.message || error) };
      }
    }
    const parent = sp.add(0xb0);
    result.parentReadSpan = spanStatus(parent, 0x1b2, 8);
    result.outputPointerSlotReadSpan = spanStatus(parent.add(0x580), 8, 8);
    result.outputSizeSlotReadSpan = spanStatus(parent.add(0x480), 8, 8);
    if (!result.parentReadSpan.readable) return result;
    const info = parent.add(0x1a60);
    result.metadataInfoReadSpan = spanStatus(info, 2, 1);
    if (result.metadataInfoReadSpan.readable) {
      try { result.metadataInfoBytes = [info.readU8(), info.add(1).readU8()]; }
      catch (error) { result.metadataInfoReadSpan = { readable: false, length: 2, reason: String(error && error.message || error) }; }
    }
    const pair = parent.add(0x1b0);
    result.metadataPairReadSpan = spanStatus(pair, 16, 8);
    if (result.metadataPairReadSpan.readable) {
      try {
        const metadata = pair.readPointer();
        const owner = pair.add(8).readPointer();
        result.metadataPointer = pointerForms(metadata);
        result.metadataOwner = pointerForms(owner);
        result.metadataObjectReadSpan = spanStatus(metadata, 0x80, 8);
        result.metadataOwnerReadSpan = spanStatus(owner, 16, 8);
      } catch (error) {
        result.metadataPairReadSpan = { readable: false, length: 16, reason: String(error && error.message || error) };
      }
    }
    return result;
  }

  function readBytes(pointer, length) {
    checkPointer(pointer, length, 1, false);
    return Array.from(new Uint8Array(pointer.readByteArray(length)));
  }

  function readBuildId(module) {
    const base = module.base;
    checkPointer(base, 64, 8, false);
    const phoff = Number(base.add(32).readU64());
    const phentsize = base.add(54).readU16();
    const phnum = base.add(56).readU16();
    if (!Number.isSafeInteger(phoff) || phentsize !== 56 || phnum > 64 || phoff + phentsize * phnum > module.size)
      fail('ELF program-header bounds');
    for (let index = 0; index < phnum; index++) {
      const at = base.add(phoff + index * phentsize);
      if (at.readU32() !== 4) continue;
      const vaddr = Number(at.add(16).readU64());
      const filesz = Number(at.add(32).readU64());
      if (!Number.isSafeInteger(vaddr) || !Number.isSafeInteger(filesz) || filesz < 12 || filesz > 0x10000) fail('ELF note bounds');
      const note = base.add(vaddr);
      checkPointer(note, filesz, 4, false);
      let cursor = 0;
      while (cursor + 12 <= filesz) {
        const nameSize = note.add(cursor).readU32();
        const descSize = note.add(cursor + 4).readU32();
        const type = note.add(cursor + 8).readU32();
        const step = 12 + ((nameSize + 3) & ~3) + ((descSize + 3) & ~3);
        if (step < 12 || step > filesz - cursor) fail('ELF note record bounds');
        if (type === 3 && nameSize === 4 && note.add(cursor + 12).readU32() === 0x00554e47 && descSize >= 8 && descSize <= 32) {
          return readBytes(note.add(cursor + 16), descSize).map(value => value.toString(16).padStart(2, '0')).join('');
        }
        cursor += step;
      }
    }
    fail('ELF Build ID absent');
  }

  function exactModule(path, buildId) {
    const modules = Process.enumerateModules().filter(module => module.path === path);
    if (modules.length !== 1 || readBuildId(modules[0]) !== buildId) fail('exact module identity: ' + path);
    return modules[0];
  }

  function guard(module, offset, expected) {
    const actual = readBytes(module.base.add(offset), 16).map(value => value.toString(16).padStart(2, '0')).join('');
    if (actual !== expected) fail('head mismatch at 0x' + offset.toString(16));
  }

  function makeCallerAuthenticator() {
    if (!Memory || typeof Memory.patchCode !== 'function' || typeof Memory.protect !== 'function' ||
        !Number.isSafeInteger(Process.pageSize) ||
        Process.pageSize < PAC_AUTH_BYTES.length) fail('PAC helper allocation unsupported');
    const getauxvalAddress = Module.getGlobalExportByName('getauxval');
    if (!getauxvalAddress || getauxvalAddress.isNull()) fail('getauxval unavailable');
    const getauxval = new NativeFunction(getauxvalAddress, 'uint64', ['uint64']);
    const hwcapValue = getauxval(AT_HWCAP);
    const hwcap = Number(typeof hwcapValue === 'number' ? hwcapValue : hwcapValue.toString()) >>> 0;
    if ((hwcap & HWCAP_PACA) !== HWCAP_PACA) fail('ARM64 PAC address authentication unavailable');

    // Keep this Frida-owned allocation alive for the lifetime of its NativeFunction.
    // Memory.alloc memory is intentionally not range-queried: Frida may cloak it.
    const codePage = Memory.alloc(Process.pageSize);
    if (!codePage || codePage.isNull()) fail('PAC helper allocation failed');
    Memory.patchCode(codePage, PAC_AUTH_BYTES.length, code => code.writeByteArray(PAC_AUTH_BYTES));
    if (Memory.protect(codePage, Process.pageSize, 'r-x') !== true) fail('PAC helper executable protection failed');
    const actual = Array.from(new Uint8Array(codePage.readByteArray(PAC_AUTH_BYTES.length)));
    if (actual.length !== PAC_AUTH_BYTES.length || actual.some((value, index) => value !== PAC_AUTH_BYTES[index]))
      fail('PAC helper readback mismatch');
    const authenticate = new NativeFunction(codePage, 'pointer', ['pointer', 'pointer']);
    return { codePage, pageSize: Process.pageSize, length: PAC_AUTH_BYTES.length, bytes: actual, authenticate };
  }

  function readLegendMetadata(find, pair) {
    checkPointer(pair, 16, 8, false);
    const metadata = pair.readPointer();
    const owner = pair.add(8).readPointer();
    checkPointer(metadata, 0x80, 8, false);
    if (metadata.isNull() || owner.isNull()) fail('metadata pair absent');
    const entry = find(metadata, Memory.allocUtf8String(LEGEND_KEY));
    const type = Number(entry[2]);
    const count = Number(entry[4].toString());
    const data = entry[5];
    let value = null;
    if (type === 0 && count === 1 && data && !data.isNull()) value = checkPointer(data, 1, 1, false).readU8();
    return { metadata, owner, type, count, data, value };
  }

  function sameMetadata(find, pair, expected, mode) {
    try {
      const current = readLegendMetadata(find, pair);
      return sameAddress(current.metadata, expected.metadata) && sameAddress(current.owner, expected.owner) &&
        current.type === 0 && current.count === 1 && current.value === mode;
    } catch (_) { return false; }
  }

  function sameModeInfo(info, mode) {
    try { return info.readU8() === mode && info.add(1).readU8() === 1; }
    catch (_) { return false; }
  }

  // Offsets are proven by the pinned vendor libexif exports and the source OEM writer:
  // ExifData + 0x10 -> the exact content passed to exif_content_add_entry;
  // ExifContent.entries + 0, count + 8, memory + 24;
  // ExifEntry.tag + 0, format + 4, components + 8, data + 16, size + 24, parent + 32.
  function snapshotContent(data) {
    checkPointer(data, 0x18, 8, false);
    const content = data.add(0x10).readPointer();
    checkPointer(content, 0x20, 8, false);
    const entries = content.readPointer();
    const count = content.add(8).readU32();
    const memory = content.add(24).readPointer();
    if (memory.isNull()) fail('ExifContent memory absent');
    checkPointer(memory, 16, 8, false);
    if (count > MAX_ENTRIES || count > 0 && entries.isNull()) fail('ExifContent entry-count bound');
    if (count) checkPointer(entries, count * 8, 8, false);
    const records = [];
    let totalBytes = 0;
    for (let index = 0; index < count; index++) {
      const entry = entries.add(index * 8).readPointer();
      checkPointer(entry, 48, 8, false);
      const tag = entry.readU32();
      const format = entry.add(4).readU32();
      const components64 = entry.add(8).readU64();
      const components = Number(components64.toString());
      if (!Number.isSafeInteger(components) || components > MAX_TOTAL_ENTRY_BYTES) fail('ExifEntry component-count bound');
      const bytesPointer = entry.add(16).readPointer();
      const size = entry.add(24).readU32();
      const parent = entry.add(32).readPointer();
      const privateState = entry.add(40).readPointer();
      checkPointer(privateState, 16, 8, false);
      const references = privateState.readU32();
      const privateMemory = privateState.add(8).readPointer();
      checkPointer(privateMemory, 8, 8, false);
      if (!sameAddress(parent, content)) fail('ExifEntry parent mismatch');
      totalBytes += size;
      if (size > MAX_TOTAL_ENTRY_BYTES || totalBytes > MAX_TOTAL_ENTRY_BYTES) fail('ExifEntry data-size bound');
      const bytes = size ? readBytes(bytesPointer, size) : [];
      records.push({ pointer: entry, tag, format, components, bytesPointer, size, parent, privateState,
        references, privateMemory, bytes });
    }
    return { data, content, entries, count, memory, records };
  }

  function sameEntry(left, right) {
    return sameAddress(left.pointer, right.pointer) && left.tag === right.tag && left.format === right.format &&
      left.components === right.components && left.size === right.size && sameAddress(left.bytesPointer, right.bytesPointer) &&
      sameAddress(left.parent, right.parent) && sameAddress(left.privateState, right.privateState) &&
      left.references === right.references && sameAddress(left.privateMemory, right.privateMemory) &&
      left.bytes.length === right.bytes.length &&
      left.bytes.every((value, index) => value === right.bytes[index]);
  }

  function sameSnapshot(left, right) {
    return sameAddress(left.data, right.data) && sameAddress(left.content, right.content) &&
      sameAddress(left.memory, right.memory) && left.count === right.count && left.records.length === right.records.length &&
      left.records.every((record, index) => sameEntry(record, right.records[index]));
  }

  function scanContentEntryIdentity(data) {
    checkPointer(data, 0x18, 8, false);
    const content = data.add(0x10).readPointer();
    checkPointer(content, 0x20, 8, false);
    const entries = content.readPointer();
    const count = content.add(8).readU32();
    if (count > MAX_ENTRIES || count && entries.isNull()) fail('ExifContent identity-scan bound');
    if (count) checkPointer(entries, count * 8, 8, false);
    const records = [];
    for (let index = 0; index < count; index++) {
      const entry = entries.add(index * 8).readPointer();
      checkPointer(entry, 40, 8, false);
      records.push({ pointer: entry, tag: entry.readU32(), parent: entry.add(32).readPointer() });
    }
    return { content, count, records };
  }

  function modeState(snapshot, mode) {
    const matches = snapshot.records.filter(record => record.tag === LEGEND_TAG);
    if (!matches.length) return { state: 'absent', matches };
    if (matches.length === 1 && matches[0].format === 1 && matches[0].components === 1 &&
        matches[0].size === 1 && matches[0].bytes[0] === mode) return { state: 'correct', matches };
    return { state: 'conflict', matches };
  }

  function verifyAdded(before, after, mode, getEntry, expectedMemory) {
    if (!sameAddress(before.data, after.data) || !sameAddress(before.content, after.content) ||
        !sameAddress(before.memory, after.memory) || after.count !== before.count + 1 ||
        before.records.length !== before.count || after.records.length !== after.count) return { ok: false, reason: 'content-shape' };
    for (let index = 0; index < before.count; index++) {
      if (!sameEntry(before.records[index], after.records[index])) return { ok: false, reason: 'prior-entry-changed' };
    }
    const added = after.records[after.count - 1];
    if (added.tag !== LEGEND_TAG || added.format !== 1 || added.components !== 1 || added.size !== 1 || added.bytes[0] !== mode ||
        !sameAddress(added.parent, before.content) || added.references !== 1 || !sameAddress(added.privateMemory, expectedMemory))
      return { ok: false, reason: 'added-entry-shape', added };
    const state = modeState(after, mode);
    if (state.state !== 'correct' || !sameAddress(getEntry(before.content, LEGEND_TAG), added.pointer))
      return { ok: false, reason: 'added-entry-lookup', added };
    return { ok: true, added };
  }

  function rollbackOwnedEntry(before, after, getEntry, removeEntry) {
    if (!sameAddress(before.data, after.data) || !sameAddress(before.content, after.content))
      return { ok: false, reason: 'content-identity-changed' };
    const oldPointers = new Set(before.records.map(record => pointerHex(record.pointer)));
    const addedModes = after.records.filter(record => record.tag === LEGEND_TAG && !oldPointers.has(pointerHex(record.pointer)));
    if (addedModes.length !== 1 || !sameAddress(addedModes[0].parent, before.content))
      return { ok: false, reason: 'owned-entry-ambiguous' };
    const owned = addedModes[0];
    if (!sameAddress(getEntry(before.content, LEGEND_TAG), owned.pointer)) return { ok: false, reason: 'owned-entry-lookup-mismatch' };
    // Vendor remove_entry clears parent and releases the content's reference. Do not unref again.
    removeEntry(before.content, owned.pointer);
    try {
      const restored = snapshotContent(before.data);
      if (getEntry(before.content, LEGEND_TAG).isNull() && sameSnapshot(before, restored))
        return { ok: true, reason: 'owned-entry-removed' };
      return { ok: false, reason: 'remove-postcondition-failed' };
    } catch (error) { return { ok: false, reason: 'remove-postcheck:' + String(error && error.message || error) }; }
  }

  function rollbackOwnedEntryAfterSnapshotError(before, data, getEntry, removeEntry) {
    try {
      const observed = scanContentEntryIdentity(data);
      if (!sameAddress(before.data, data) || !sameAddress(before.content, observed.content))
        return { ok: false, reason: 'content-identity-changed' };
      const oldPointers = new Set(before.records.map(record => pointerHex(record.pointer)));
      const owned = observed.records.filter(record => record.tag === LEGEND_TAG && !oldPointers.has(pointerHex(record.pointer)));
      if (owned.length !== 1 || !sameAddress(owned[0].parent, before.content))
        return { ok: false, reason: 'owned-entry-ambiguous' };
      if (!sameAddress(getEntry(before.content, LEGEND_TAG), owned[0].pointer))
        return { ok: false, reason: 'owned-entry-lookup-mismatch' };
      removeEntry(before.content, owned[0].pointer);
      const absent = getEntry(before.content, LEGEND_TAG).isNull();
      const restored = snapshotContent(data);
      if (absent && sameSnapshot(before, restored)) return { ok: true, reason: 'owned-entry-removed-after-snapshot-error' };
      return { ok: false, reason: 'remove-postcondition-failed' };
    } catch (error) { return { ok: false, reason: 'identity-rollback:' + String(error && error.message || error) }; }
  }

  function runtimeApi() {
    const spec = {
      sourcePath: '/data/vendor/camera/leica-moment-nezha28/raw-original-100/com.xiaomi.plugin.jpegrAggr.so',
      sourceBuildId: '53a18ba9a32915174d71b62e06d99180',
      source: {
        customEntry: { offset: 0x1874c, head: '3f2303d5ffc302d1fd7b05a9fc6f06a9' },
        site: { offset: 0x18aa8, head: '000340f9190100901801009039e347f9' },
        addTag: { offset: 0x18dfc, head: '3f2303d5fd7bbaa9fb0b00f9fa6702a9' },
        call: { returnOffset: 0x1e38c, callHead: '045700941d000014e807409108011991' },
        imports: [
          [0x39310, 0x11358], // exif_data_new_from_data
          [0x39318, 0x17ed8], // exif_mem_new_default
          [0x39320, 0x12b98], // exif_data_unref
          [0x39330, 0x12050], // exif_data_save_data
          [0x39338, 0x17e2c], // exif_mem_unref
          [0x39340, 0x1338c], // exif_entry_new_mem
          [0x39348, 0x109b0], // exif_content_add_entry
          [0x39350, 0x1648c], // exif_entry_initialize
          [0x39358, 0x17e84], // exif_mem_alloc
          [0x39360, 0x12d5c], // exif_data_get_byte_order
          [0x39370, 0x13434]  // exif_entry_unref
        ]
      },
      vendor: {
        path: '/vendor/lib64/libexif.so',
        buildId: '51216e683ae363df222a9ad017661513',
        addEntry: { offset: 0x109b0, head: '3f2303d5fd7bbea9f44f01a9fd030091' },
        getEntry: { offset: 0x10ab8, head: '5f2403d5800100b4080840b928010034' },
        removeEntry: { offset: 0x10af0, head: '3f2303d5fd7bbda9f65701a9f44f02a9' },
        entryRef: 0x13404,
        entryUnref: 0x13434,
        memFree: 0x17e68,
        memRealloc: 0x17eb4,
        gotEntryRef: 0x230e0,
        gotEntryUnref: 0x230a8,
        gotMemFree: 0x23098,
        gotMemRealloc: 0x230d8
      },
      metadata: {
        path: '/odm/lib64/libcom.xiaomi.metadatautils.so',
        buildId: '3c38d5e1c4299ddc32bd8cd950c967ff',
        findOffset: 0xdf30,
        findHead: '3f2303d5ff0301d1fd7b01a9f51300f9'
      }
    };

    let state = null;
    let logs = 0;
    let logWrite = null;
    let logTag = null;
    const stats = { entered: 0, callerMatches: 0, eligible: 0, added: 0, alreadyCorrect: 0, refused: 0, helperNoop: 0, rolledBack: 0, rollbackFailed: 0, errors: 0 };
    function log(event, detail) {
      if (logs >= 16) return;
      logs++;
      try {
        if (logWrite) logWrite(4, logTag, Memory.allocUtf8String(JSON.stringify({ event: 'shared-exif-380-' + event, detail })));
      } catch (_) {}
    }
    function verifyGot(module, slotOffset, target) {
      const slot = module.base.add(slotOffset);
      checkPointer(slot, Process.pointerSize, Process.pointerSize, false);
      if (!sameAddress(slot.readPointer(), target)) fail('vendor relocation target mismatch at 0x' + slotOffset.toString(16));
    }
    function stop() {
      if (state && state.hook) state.hook.detach();
      state = null;
      return snapshot();
    }
    function snapshot() {
      return Object.assign({}, stats, { installed: !!state, pacHelperRetained: !!(state && state.pacHelper && state.pacHelper.codePage),
        logs, hookOffset: '0x18aa8' });
    }
    function install() {
      if (state) return snapshot();
      if (Process.arch !== 'arm64' || Process.pointerSize !== 8) fail('arm64 required');
      const source = exactModule(spec.sourcePath, spec.sourceBuildId);
      const vendor = exactModule(spec.vendor.path, spec.vendor.buildId);
      const metadata = exactModule(spec.metadata.path, spec.metadata.buildId);
      guard(source, spec.source.customEntry.offset, spec.source.customEntry.head);
      guard(source, spec.source.site.offset, spec.source.site.head);
      guard(source, spec.source.addTag.offset, spec.source.addTag.head);
      guard(source, spec.source.call.returnOffset - 4, spec.source.call.callHead);
      guard(vendor, spec.vendor.addEntry.offset, spec.vendor.addEntry.head);
      guard(vendor, spec.vendor.getEntry.offset, spec.vendor.getEntry.head);
      guard(vendor, spec.vendor.removeEntry.offset, spec.vendor.removeEntry.head);
      guard(metadata, spec.metadata.findOffset, spec.metadata.findHead);
      for (const [slotOffset, exportOffset] of spec.source.imports)
        verifyGot(source, slotOffset, vendor.base.add(exportOffset));
      verifyGot(vendor, spec.vendor.gotEntryRef, vendor.base.add(spec.vendor.entryRef));
      verifyGot(vendor, spec.vendor.gotEntryUnref, vendor.base.add(spec.vendor.entryUnref));
      verifyGot(vendor, spec.vendor.gotMemFree, vendor.base.add(spec.vendor.memFree));
      verifyGot(vendor, spec.vendor.gotMemRealloc, vendor.base.add(spec.vendor.memRealloc));

      const find = new NativeFunction(metadata.base.add(spec.metadata.findOffset),
        ['uint', 'uint', 'int', 'uint', 'uint64', 'pointer'], ['pointer', 'pointer']);
      const getEntry = new NativeFunction(vendor.base.add(spec.vendor.getEntry.offset), 'pointer', ['pointer', 'int']);
      const removeEntry = new NativeFunction(vendor.base.add(spec.vendor.removeEntry.offset), 'void', ['pointer', 'pointer']);
      const addTag = new NativeFunction(source.base.add(spec.source.addTag.offset), 'void',
        ['pointer', 'pointer', 'pointer', 'int', 'pointer', 'int', 'int', 'int']);
      logWrite = new NativeFunction(Module.getGlobalExportByName('__android_log_write'), 'int', ['int', 'pointer', 'pointer']);
      logTag = Memory.allocUtf8String('LeicaBokehLegendExif');

      const pacHelper = makeCallerAuthenticator();

      const caller = source.base.add(spec.source.call.returnOffset);
      const hookAddress = source.base.add(spec.source.site.offset);
      let hook = null;
      try {
        hook = Interceptor.attach(hookAddress, {
          onEnter() {
            stats.entered++;
            const context = this.context;
            let auth = { value: null, error: null };
            try {
              const stack = checkPointer(context.sp, 0x60, 16, false);
              const savedCaller = stack.add(0x58).readPointer();
              const parentForAuth = stack.add(0xb0);
              auth.value = pacHelper.authenticate(savedCaller, parentForAuth);
              if (!auth.value || auth.value.isNull()) throw new Error('PAC helper returned null');
            } catch (authFailure) {
              auth.error = String(authFailure && authFailure.message || authFailure);
            }
            try { log('entry-probe', earlyProbe(context, caller, this.returnAddress, auth)); }
            catch (probeError) { log('entry-probe-error', String(probeError && probeError.message || probeError)); }
            try {
              const stack = checkPointer(context.sp, 0x60, 16, false);
              const savedCaller = stack.add(0x58).readPointer();
              if (auth.error || !auth.value || !auth.value.equals(caller)) {
                stats.refused++;
                log('refuse', { reason: auth.error ? 'caller-auth-failed' : 'caller-mismatch', authError: auth.error,
                  savedLR: pointerForms(savedCaller), authenticatedLR: pointerForms(auth.value), expectedCaller: pointerForms(caller) });
                return;
              }
              stats.callerMatches++;

              const parent = stack.add(0xb0);
              checkPointer(parent, 0x1b2, 8, false);
              const expectedFrame = stack.add(0x50);
              const expectedOutput = parent.add(0x580);
              const expectedSize = parent.add(0x480);
              if (!context.fp || !context.x22 || !context.x21 ||
                  !sameAddress(context.fp, expectedFrame) || !sameAddress(context.x22, expectedOutput) ||
                  !sameAddress(context.x21, expectedSize)) {
                stats.refused++;
                log('refuse', { reason: 'source-frame-or-output-slots', fpMatches: !!context.fp && sameAddress(context.fp, expectedFrame), x22Matches: !!context.x22 && sameAddress(context.x22, expectedOutput), x21Matches: !!context.x21 && sameAddress(context.x21, expectedSize), fp: pointerForms(context.fp), x22: pointerForms(context.x22), x21: pointerForms(context.x21) });
                return;
              }
              const info = checkPointer(parent.add(0x1a60), 2, 1, false);
              const mode = info.readU8();
              const ready = info.add(1).readU8();
              const pair = context.x24;
              if (!sameAddress(pair, parent.add(0x1b0)) || ![1, 2, 3].includes(mode) || ready !== 1) {
                stats.refused++;
                log('refuse', { reason: 'source-owner-or-mode-gate', mode, ready, x24: pointerForms(pair), expectedPair: pointerForms(parent.add(0x1b0)) });
                return;
              }
              const metadataState = readLegendMetadata(find, pair);
              if (metadataState.type !== 0 || metadataState.count !== 1 || metadataState.value !== mode) {
                stats.refused++;
                log('refuse', { reason: 'metadata-mode-gate', mode, metadataType: metadataState.type, metadataCount: metadataState.count, metadataMode: metadataState.value });
                return;
              }

              const plugin = context.x19;
              const data = context.x20;
              const memory = context.x23;
              checkPointer(plugin, 1, 1, false);
              checkPointer(data, 0x18, 8, false);
              checkPointer(memory, 8, 8, false);
              const before = snapshotContent(data);
              const initialMode = modeState(before, mode);
              if (initialMode.state === 'correct') {
                stats.alreadyCorrect++;
                log('already-correct', { mode, entries: before.count });
                return;
              }
              if (initialMode.state !== 'absent' || before.count >= MAX_ENTRIES) {
                stats.refused++;
                log('refuse', { reason: initialMode.state === 'conflict' ? 'existing-mode-conflict' : 'content-entry-bound', mode, modeTagState: initialMode.state, modeTagCount: initialMode.matches.length, entryCount: before.count });
                return;
              }
              stats.eligible++;

              const modeBytes = Memory.alloc(1);
              modeBytes.writeU8(mode);
              let helperError = null;
              try { addTag(plugin, data, memory, LEGEND_TAG, modeBytes, 1, 1, 1); }
              catch (error) { helperError = String(error && error.message || error); }

              let after;
              try { after = snapshotContent(data); }
              catch (error) {
                const rollback = rollbackOwnedEntryAfterSnapshotError(before, data, getEntry, removeEntry);
                if (rollback.ok) {
                  stats.rolledBack++;
                  log('rolled-back', { mode, reason: 'snapshot-error:' + String(error && error.message || error) });
                } else {
                  stats.rollbackFailed++;
                  log('rollback-failed', { mode, reason: rollback.reason, snapshotError: String(error && error.message || error), helperError });
                }
                return;
              }
              const post = verifyAdded(before, after, mode, getEntry, memory);
              const modeInfoStillSame = sameModeInfo(info, mode);
              const metadataStillSame = sameMetadata(find, pair, metadataState, mode);
              if (post.ok && modeInfoStillSame && metadataStillSame && !helperError) {
                stats.added++;
                log('added', { mode, entriesBefore: before.count, entriesAfter: after.count });
                return;
              }
              if (after.count === before.count && sameSnapshot(before, after)) {
                stats.helperNoop++;
                log('helper-noop', { mode, reason: helperError || (!modeInfoStillSame ? 'mode-info-changed' :
                  !metadataStillSame ? 'metadata-changed' : post.reason) });
                return;
              }
              const rollback = rollbackOwnedEntry(before, after, getEntry, removeEntry);
              if (rollback.ok) {
                stats.rolledBack++;
                log('rolled-back', { mode, reason: helperError || (!modeInfoStillSame ? 'mode-info-changed' :
                  !metadataStillSame ? 'metadata-changed' : post.reason) });
              } else {
                stats.rollbackFailed++;
                log('rollback-failed', { mode, reason: rollback.reason });
              }
            } catch (error) {
              stats.errors++;
              log('error', String(error && error.message || error));
            }
          }
        });
      } catch (error) {
        if (hook && typeof hook.detach === 'function') hook.detach();
        throw error;
      }
      state = { hook, sourcePath: source.path, vendorPath: vendor.path, pacHelper };
      log('installed', { source: source.path, vendor: vendor.path });
      return snapshot();
    }
    return { install, stop, snapshot };
  }

  return { runtimeApi, snapshotContent, sameSnapshot, verifyAdded, rollbackOwnedEntry, LEGEND_TAG, PAC_AUTH_BYTES };
});
trialLoads.push(function () { try { return globalThis.legendBokehSharedExif380.install(); } catch (error) { const result={installed:false,failClosed:true,error:String(error&&error.message||error)}; send({event:'shared-exif-380-disabled',result}); return result; } });
trialStops.push(['legend-shared-exif380', function () { return globalThis.legendBokehSharedExif380.stop(); }]);
// END LEGEND_SHARED_EXIF_380
// Exact Nezha .28 source-AIO adapter. Target-engine offsets remain in each profile's own map.
trialLoads.push(function(){
  'use strict';
  if(typeof Process==='undefined')throw Error('Source AIO requires runtime');
  const path='/data/vendor/camera/leica-moment-nezha28/raw-original-100/com.xiaomi.plugin.mialgoallinone.so';
  const expected='d575eee6a1ea9bd83fb2ff5e3bc61f32';
  const initName='_ZN20MiAlgoAllinOnePlugin25initMialgoAiAllinOneParasEP10CreateInfo';
  const enabledName='_ZN20MiAlgoAllinOnePlugin9isEnabledE9MiaParams';
  const destroyName='_ZN20MiAlgoAllinOnePlugin7destroyEv';
  const instances=new Set(),handles=[];let stopped=false,observations=0,errors=0;
  function emit(event){if(observations++<64)send(Object.assign({event},event.data||{}));}
  function untag(p){return p.and(ptr('0x00ffffffffffffff'));}
  function span(p,n,write){
    if(!p||p.isNull()||!Number.isSafeInteger(n)||n<0||n>512)return false;
    const a=untag(p),r=Process.findRangeByAddress(a);
    return !!r&&r.protection.includes('r')&&(!write||r.protection.includes('w'))&&a.compare(r.base)>=0&&a.add(n).compare(r.base.add(r.size))<=0;
  }
  function bytes(p,n){return Array.from(new Uint8Array(p.readByteArray(n)),x=>x.toString(16).padStart(2,'0')).join('');}
  function buildId(m){
    const b=m.base;if(b.readU32()!==0x464c457f||b.add(4).readU8()!==2||b.add(5).readU8()!==1)throw Error('AIO ELF64LE');
    const off=Number(b.add(32).readU64()),size=b.add(54).readU16(),count=b.add(56).readU16();
    if(!Number.isSafeInteger(off)||off<0||off>4096||size!==56||count>32)throw Error('AIO ELF header bound');
    for(let i=0;i<count;i++){
      const ph=b.add(off+i*size);if(ph.readU32()!==4)continue;
      const va=Number(ph.add(16).readU64()),n=Number(ph.add(40).readU64());
      if(!Number.isSafeInteger(va)||va<0||va>m.size||!Number.isSafeInteger(n)||n<0||n>4096)throw Error('AIO ELF note bound');
      for(let j=0;j+12<=n;){
        const p=b.add(va+j),namesz=p.readU32(),desc=p.add(4).readU32(),type=p.add(8).readU32(),next=12+((namesz+3)&~3)+((desc+3)&~3);
        if(next<12||next>n-j)throw Error('AIO ELF note size');
        if(type===3&&namesz===4&&p.add(12).readU32()===0x00554e47&&desc===16)return bytes(p.add(16),desc);
        j+=next;
      }
    }
    throw Error('AIO Build ID absent');
  }
  function name(p){
    if(!span(p,16,false))throw Error('AIO string header span');
    const tag=p.readU8(),long=(tag&1)!==0,n=long?Number(p.add(8).readU64()):tag>>>1;
    if(!Number.isSafeInteger(n)||n<0||n>256)throw Error('AIO name bound');
    const data=long?p.add(16).readPointer():p.add(1);
    if(!span(data,n,false))throw Error('AIO name span');
    return n===0?'':data.readUtf8String(n);
  }
  function install(m){
    if(m.path!==path||buildId(m)!==expected)throw Error('AIO source identity');
    const init=m.getExportByName(initName),enabled=m.getExportByName(enabledName),destroy=m.getExportByName(destroyName);
    if(!init.equals(m.base.add(0x25f8c))||init.readU32()!==0xd503233f||
       !enabled.equals(m.base.add(0x26218))||!destroy.equals(m.base.add(0x437b4))||destroy.readU32()!==0xd503233f||
       bytes(m.base.add(0x26e64),16)!=='68ee40b9290090521f01096ba1030054')throw Error('AIO source entry guards');
    handles.push(Interceptor.attach(init,{
      onEnter(args){
        try{
          this.object=args[0];const info=args[1];if(!span(info,0x44,false)||!span(this.object,0xec,true))return;
          this.camera=info.add(0x3c).readU32();this.operation=info.add(0x40).readU32();
          this.adapt=false;if(this.camera!==769||this.operation!==0x8002)return;
          this.names=[name(info.add(8)),name(info.add(0x20))];
          const node=this.names.some(n=>/^(?:(?:legendsnapshot|legendmonopansnapshot)_)?AllinOne(?:RawEmbeder)?Instance0$/.test(n));
          const pipeline=this.names.some(n=>n==='legendsnapshot'||n==='legendmonopansnapshot'||/^(?:legendsnapshot|legendmonopansnapshot)_AllinOne/.test(n));
          this.adapt=node&&pipeline;
        }catch(e){errors++;this.error=String(e);}
      },
      onLeave(){
        if(!this.adapt||stopped)return;
        try{
          if(instances.size>=512)throw Error('AIO active instance cap');
          const field=this.object.add(0xe8);if(!span(field,4,true))throw Error('AIO physical ID span');
          const before=field.readU32();if(before!==769)throw Error('AIO physical ID value');
          field.writeU32(1);if(field.readU32()!==1)throw Error('AIO physical ID readback');
          instances.add(untag(this.object).toString());emit({event:'legend-aio-physical-id-adapter',data:{camera:this.camera,operation:this.operation,names:this.names,before,after:1,sharedMetadataWritten:false}});
        }catch(e){errors++;emit({event:'legend-aio-adapter-error',data:{error:String(e)}});}
      }
    }));
    handles.push(Interceptor.attach(m.base.add(0x26e68),{onEnter(){
      if(stopped)return;
      try{
        const c=this.context,object=c.x19,key=untag(object).toString(),role=c.x23.toInt32(),operation=c.x8.toInt32();
        if(!instances.has(key)||operation!==0x8002||!span(object.add(0xec),4,false)||object.add(0xec).readU32()!==0x8002)return;
        const projected=role>=1&&role<=4;if(projected)c.x8=ptr(0x8001);
        emit({event:'legend-native-role-selector',data:{role,operation,selectorOperation:c.x8.toInt32(),projected,sharedMetadataWritten:false,objectOperationWritten:false}});
      }catch(e){errors++;emit({event:'legend-native-role-error',data:{error:String(e)}});}
    }}));
    handles.push(Interceptor.attach(destroy,{onEnter(args){try{instances.delete(untag(args[0]).toString());}catch(e){errors++;}}}));
  }
  function stop(){stopped=true;let detached=0;for(const h of handles.splice(0).reverse())try{h.detach();detached++;}catch(_){errors++;}instances.clear();return {detached,errors,tracked:0,providerRestartBeforeUnload:true};}
  try{
    const modules=Process.enumerateModules().filter(m=>m.path===path);
    if(modules.length!==1)throw Error('AIO source module count '+modules.length);
    install(modules[0]);send({event:'legend-aio-source-ready',buildId:expected,entries:['0x25f8c','0x26e68','0x437b4'],sourceOnly:true,targetOffsetsUsed:false});
  }catch(e){errors++;stop();send({event:'legend-aio-source-disabled',error:String(e),mutationsDisabled:true});throw e;}
  trialStops.push(['m10r_bokeh_source_aio.js',stop]);
  return {event:'legend-aio-source-ready',installed:true,providerRestartBeforeUnload:true};
});
rpc.exports={load(){const values=trialLoads.map(load=>load());globalThis.isolatedFactoryRpc.arm();try{values.push(metadataQuery());}catch(e){values.push({event:"metadata-query-error",error:String(e)});}return values;},metadataquery(){return metadataQuery();},stop(){return trialStops.map(([name,stop],index)=>{send({event:"trial-component-stop-enter",name,index});try{const result=stop();send({event:"trial-component-stop-leave",name,index,status:"returned"});return {name,result};}catch(e){const error=String(e);send({event:"trial-component-stop-leave",name,index,status:"threw",error});return {name,error};}});}};

return rpc.exports;})();
(()=>{
const gammaLog=new NativeFunction(Module.getGlobalExportByName('__android_log_write'),'int',['int','pointer','pointer']);const gammaTag=Memory.allocUtf8String('LeicaGammaAudit');const send=row=>gammaLog(4,gammaTag,Memory.allocUtf8String(JSON.stringify(row)));
'use strict';
// Observe real AISP lookups; do not create metadata or replace tone curves.
function wanted(name) { return /gamma|gtm|previewAeRatio/i.test(name); }
function entryBytes(type, count) {
  if (type === 6 || count === 0) return 0;
  if (!Number.isSafeInteger(count) || count < 0 || count > 1048576 || type < 0 || type > 5) throw Error('Metadata bounds');
  return count * [1,4,4,8,8,8][type];
}
if (typeof Process === 'undefined') {
  const assert = require('assert');
  assert(wanted('org.quic.camera.GammaData.OfflineGammaOutput'));
  assert(wanted('previewAeRatio') && !wanted('legendMode'));
  assert.equal(entryBytes(2, 256), 1024);
  assert.equal(entryBytes(6, 0), 0);
  assert.throws(() => entryBytes(2, -1));
  console.log('gamma metadata observer checks passed');
} else {
  const meta = Process.getModuleByName('libcom.xiaomi.metadatautils.so');
  const address = meta.getExportByName('_ZNK10MiMetadata4findEPKc');
  const hex = (p,n) => Array.from(new Uint8Array(p.readByteArray(n)), b=>b.toString(16).padStart(2,'0')).join('');
  if (meta.path !== '/odm/lib64/libcom.xiaomi.metadatautils.so' || !address.equals(meta.base.add(0xdf30)) || hex(address,16) !== '3f2303d5ff0301d1fd7b01a9f51300f9') throw Error('Metadata entry identity');
  const counts = new Map(); let errors = 0;
  const find = new NativeFunction(address,['uint','uint','int','uint','uint64','pointer'],['pointer','pointer']);
  const keys = Object.fromEntries(['org.quic.camera.GammaData.OfflineGammaOutput','org.quic.camera.gtminfo.OfflineGTMInfo','xiaomi.hdr.previewAeRatio'].map(n=>[n,Memory.allocUtf8String(n)]));
  const hooks=[];
  const helperBases=new Set();
  function addHelper(m) {
    if(m.name!=='libmetadataHelper.so'||helperBases.has(m.base.toString()))return;
    helperBases.add(m.base.toString());
    for (const s of m.enumerateExports().filter(s=>s.type==='function'&&/GetGammaOutput|GetGTMTable|GetPreviewAeRatio/.test(s.name))) {
      hooks.push(Interceptor.attach(s.address,{
        onEnter(args) {
          const key=m.path+':'+s.name,n=(counts.get(key)||0)+1;counts.set(key,n);
          this.row=null;if(n>8)return;
          try {
            const metadata=args[1].readPointer();
            const name=s.name.includes('GetGammaOutput')?'org.quic.camera.GammaData.OfflineGammaOutput':s.name.includes('GetGTMTable')?'org.quic.camera.gtminfo.OfflineGTMInfo':'xiaomi.hdr.previewAeRatio';
            const x=find(metadata,keys[name]),count=Number(x[4].toString()),bytes=entryBytes(x[2],count),data=x[5].and(ptr('0x00ffffffffffffff'));
            this.row={event:'tone-helper-result',path:m.path,symbol:s.name,n,metadata:metadata.toString(),name,tag:x[0],type:x[2],count,bytes,present:bytes>0&&!data.isNull()};
            if(this.row.present){const size=Math.min(bytes,64),range=Process.findRangeByAddress(data);if(!range||!range.protection.includes('r')||data.add(size).compare(range.base.add(range.size))>0)throw Error('Payload range');this.row.head=hex(data,size);}
          }catch(e){errors++;send({event:'gamma-observer-error',error:String(e)});}
        },
        onLeave(result){if(this.row)send({...this.row,status:result.toInt32()});}
      }));
    }
  }
  const observer=Process.attachModuleObserver({onAdded:addHelper});
  send({event:'gamma-observer-ready',readOnly:true,pid:Process.id});
  rpc.exports={stop(){observer.detach();for(const h of hooks)h.detach();Interceptor.flush();return {readOnly:true,errors,counts:Object.fromEntries(counts)};}};
}

})();
rpc.exports=originalNativeApi;

;(async()=>{try{const result=await rpc.exports.load();send({event:"__leica_ready__",result});}catch(error){send({event:"__leica_failed__",error:String(error),stack:error.stack});}})();
