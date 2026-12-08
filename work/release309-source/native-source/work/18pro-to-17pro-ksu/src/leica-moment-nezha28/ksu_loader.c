/* On-device loader for the exact, already-tested provider scripts. */
#include "frida-core.h"
#include <errno.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

static gint ready, failed, native_progress;
static const char *phase;
/* Eternalized scripts lose their host receiver. Keep bounded, camera-only
 * event summaries in logcat without dumping raw metadata or image buffers. */
static const char *trace_prefix =
  "(()=>{try{const original=globalThis.send;const counts=new Map();"
  "const log=new NativeFunction(Process.getModuleByName('liblog.so').getExportByName('__android_log_write'),'int',['int','pointer','pointer']);"
  "const tag=Memory.allocUtf8String('LeicaNativeEvents');let total=0;"
  "return function(value,data){try{if(value&&typeof value.event==='string'&&total<2000){"
  "if(['native-awb-stats','aec-shadow-stats'].includes(value.event)&&Array.isArray(value.stats)&&value.stats.every(v=>v&&Array.isArray(v.values)&&v.values.every(n=>n===0)))return original(value,data);"
  "const kind=['mask','algoDelay','storageDelay','timer','loading','cancel'].includes(value.kind)?value.kind:null;"
  "const bucket=value.event+(kind?':'+kind:'');const n=counts.get(bucket)||0;if(n<24){counts.set(bucket,n+1);total++;"
  "const row={event:value.event,pid:Process.id,n:n+1};"
  "if(kind)row.kind=kind;"
  "for(const k of ['stage','result','mode','legend','module','operation','request','sensor','camera','thread','name','path','error','routing','originalChiReady']){"
  "const v=value[k];if(['string','number','boolean'].includes(typeof v))row[k]=typeof v==='string'?v.slice(0,200):v;}"
  "for(const k of ['before','afterSource']){const v=value[k];if(v&&typeof v==='object'){"
  "const summary={};for(const field of ['disabledNodes','throughPaths','disabledPorts']){"
  "const n=v[field];if(Number.isSafeInteger(n)&&n>=0&&n<=4096)summary[field]=n;}"
  "if(Object.keys(summary).length)row[k]=summary;}}"
  "if(value.event==='legend-snapshot-graph'){"
  "for(const k of ['type','flag68'])if(Number.isInteger(value[k])&&value[k]>=0&&value[k]<=255)row[k]=value[k];"
  "for(const k of ['before','after'])if(typeof value[k]==='string'&&/^\\/odm\\/etc\\/camera\\/xiaomi\\/[a-z0-9_]+\\.json$/.test(value[k]))row[k]=value[k].split('/').pop();"
  "const m=value.metadata;if(m&&m.module===256&&[1,2].includes(m.legend))row.legend=m.legend;}"
  "if(value.event==='dsac-policy-original-return'){"
  "if(typeof value.originalBool==='boolean')row.originalBool=value.originalBool;"
  "for(const k of ['delayReturnUnsigned','policyBeforeRawU32','policyAfterRawU32'])if(Number.isSafeInteger(value[k])&&value[k]>=0&&value[k]<=4294967295)row[k]=value[k];}"
  "if(['native-awb-stats','aec-shadow-stats'].includes(value.event)&&Array.isArray(value.stats)){"
  "row.stats=value.stats.slice(0,3).filter(v=>v&&[0,2,3].includes(v.camera)&&Array.isArray(v.values)&&v.values.length<=26&&v.values.every(n=>Number.isSafeInteger(n)&&n>=0&&n<=4294967295)).map(v=>({camera:v.camera,values:v.values.slice()}));}"
  "log(4,tag,Memory.allocUtf8String(JSON.stringify(row)));}}}catch(e){}return original(value,data);};}catch(e){globalThis.send({event:'native-trace-unavailable',error:String(e)});return globalThis.send;}})()";
static void step(const char *value) {
  phase = value;
  printf("LOADER_PHASE phase=%s monotonic_us=%lld\n", value, (long long)g_get_monotonic_time()); fflush(stdout);
}
static void message(FridaScript *script, const gchar *json, GBytes *data, gpointer user) {
  (void)script; (void)data; (void)user;
  puts(json); fflush(stdout);
  if (strstr(json, "\"native-awb-stage\""))
    g_atomic_int_set(&native_progress, (gint)(g_get_monotonic_time() / G_USEC_PER_SEC));
  if (strstr(json, "\"__leica_ready__\"")) {
    g_atomic_int_set(&ready, TRUE);
  }
  if (strstr(json, "\"type\":\"error\"") || strstr(json, "\"__leica_failed__\"")) g_atomic_int_set(&failed, TRUE);
}
static void check(GError *error) {
  if (error != NULL) { fprintf(stderr, "LOADER_FAILED phase=%s error=%s\n", phase, error->message); exit(1); }
}
int main(int argc, char **argv) {
  if (argc != 5 || (strcmp(argv[4], "retain") && strcmp(argv[4], "temporary"))) return 2;
  char *end; errno = 0; unsigned long pid = strtoul(argv[2], &end, 10);
  if (errno || *end || pid < 2 || pid > 4194304) return 2;
  if (strncmp(argv[1], "127.0.0.1:", 10)) return 2;
  const char *name = strrchr(argv[3], '/');
  printf("LOADER_START script=%s target=%lu mode=%s\n", name ? name + 1 : argv[3], pid, argv[4]); fflush(stdout);
  alarm(name && (!strcmp(name + 1, "awb-live.js") || !strcmp(name + 1, "awb-ready.js")) ? 360 : 60); frida_init();
  GError *error = NULL; gchar *source = NULL;
  if (!g_file_get_contents(argv[3], &source, NULL, &error)) { check(error); return 1; }
  FridaDeviceManager *manager = frida_device_manager_new();
  step("connect");
  FridaDevice *device = frida_device_manager_add_remote_device_sync(manager, argv[1], NULL, NULL, &error); check(error);
  step("attach");
  FridaSession *session = frida_device_attach_sync(device, (guint)pid, NULL, NULL, &error); check(error);
  FridaScriptOptions *options = frida_script_options_new();
  frida_script_options_set_runtime(options, FRIDA_SCRIPT_RUNTIME_QJS);
  step("create");
  /* Preserve top-level native owners: enclosing the script in a function lets
   * QJS collect CModules that original callbacks still execute. */
  GRegex *send_calls = g_regex_new("(?<![\\w.$])send[\\t \\r\\n]*\\(", 0, 0, &error); check(error);
  gchar *logged_source = g_regex_replace_literal(send_calls, source, -1, 0, "__leicaTraceSend(", 0, &error); check(error);
  gchar *traced_source = g_strconcat("'use strict';const __leicaTraceSend=", trace_prefix, ";\n", logged_source, NULL);
  FridaScript *script = frida_session_create_script_sync(session, traced_source, options, NULL, &error); check(error);
  g_signal_connect(script, "message", G_CALLBACK(message), NULL);
  step("load");
  frida_script_load_sync(script, NULL, &error); check(error);
  if (name && !strcmp(name + 1, "awb-live.js")) {
    step("start-native");
    frida_script_post(script, "{\"type\":\"leica-start\"}", NULL);
  }
  step("wait-ready");
  /* Frida can deliver readiness on its own context. Never sleep indefinitely
   * in the default context after that other thread has already signalled it. */
  while (!g_atomic_int_get(&ready) && !g_atomic_int_get(&failed)) {
    g_main_context_iteration(NULL, FALSE);
    if (g_atomic_int_get(&ready) || g_atomic_int_get(&failed)) break;
    gint progress = g_atomic_int_get(&native_progress);
    if (progress && g_get_monotonic_time() / G_USEC_PER_SEC - progress >= 45) {
      fprintf(stderr, "LOADER_FAILED phase=native-awb-stall timeout=45\n");
      return 1;
    }
    g_usleep(10000);
  }
  if (g_atomic_int_get(&failed)) return 1;
  step("ready");
  step(!strcmp(argv[4], "retain") ? "eternalize" : "unload");
  if (!strcmp(argv[4], "retain")) frida_script_eternalize_sync(script, NULL, &error);
  else frida_script_unload_sync(script, NULL, &error);
  check(error);
  step("detach");
  frida_session_detach_sync(session, NULL, &error); check(error);
  puts("LEICA_LOADER_OK"); fflush(stdout);
  return 0;
}
