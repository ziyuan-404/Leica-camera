"""Exercise the real C wait loop when Frida signals on another thread."""
from pathlib import Path
import subprocess
import tempfile

source = Path(__file__).with_name('ksu_loader.c').read_text()
loop = source.split('  while (!g_atomic_int_get(&ready)', 1)[1].split('  if (g_atomic_int_get(&failed))', 1)[0]
loop = 'while (!g_atomic_int_get(&ready)' + loop
program = '''
#include <pthread.h>
#include <unistd.h>
#include <stdio.h>
#include <string.h>
#define FALSE 0
#define G_USEC_PER_SEC 1000000
typedef int gint;
static int ready,failed,native_progress;
static long long g_get_monotonic_time(void){return 100000000;}
#define g_atomic_int_get(p) __atomic_load_n(p,__ATOMIC_SEQ_CST)
#define g_atomic_int_set(p,v) __atomic_store_n(p,v,__ATOMIC_SEQ_CST)
#define g_usleep usleep
static void g_main_context_iteration(void *p,int block){if(block)pause();}
static void *signal_ready(void *p){usleep(30000);g_atomic_int_set(&ready,1);return 0;}
int main(int argc,char **argv){
if(argc>1 && !strcmp(argv[1],"stalled"))native_progress=55;
if(argc>1 && !strcmp(argv[1],"active"))native_progress=99;
pthread_t thread;pthread_create(&thread,0,signal_ready,0);
''' + loop + '''
pthread_join(thread,0);puts("PASS: asynchronous readiness exits wait without a default-context event");return 0;}
'''
with tempfile.TemporaryDirectory() as folder:
    c = Path(folder) / 'wait.c'; c.write_text(program)
    binary = Path(folder) / 'wait'
    subprocess.run(['cc', '-pthread', str(c), '-o', str(binary)], check=True)
    for mode in ('waiting-chi', 'active', 'stalled'):
        result = subprocess.run([str(binary), mode], timeout=2)
        assert result.returncode == (1 if mode == 'stalled' else 0), mode
    print('PASS: native stall returns to recovery at 45s; first-use wait and active progress remain valid')
