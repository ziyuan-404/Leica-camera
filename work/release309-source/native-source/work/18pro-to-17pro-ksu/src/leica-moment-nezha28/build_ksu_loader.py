"""Rebuild the on-device loader with the installed NDK and existing Frida devkit."""
from pathlib import Path
import subprocess
S=Path(__file__).resolve().parent
subprocess.run(['python3',str(S/'check_trace_summary.py')],check=True)
subprocess.run(['python3',str(S/'check_loader_wait.py')],check=True)
R=S.parents[1]/'runtime/frida-core-android'
clang=Path('/Users/kobbin/.local/ffmpeg-build/android-ndk-r27d/toolchains/llvm/prebuilt/darwin-x86_64/bin/aarch64-linux-android34-clang')
subprocess.run([str(clang),'-DANDROID','-O2','-ffunction-sections','-fdata-sections','-I'+str(R),str(S/'ksu_loader.c'),'-o',str(R/'leica-loader'),'-L'+str(R),'-lfrida-core','-llog','-ldl','-lm','-pthread','-Wl,--export-dynamic'],check=True)
subprocess.run([str(clang.parent/'llvm-strip'),'--strip-debug',str(R/'leica-loader')],check=True)
subprocess.run([str(clang),'-O2','-Wall','-Wextra','-Werror','-shared','-fPIC',
                str(S/'ksu_socket_label.c'),'-o',str(R/'leica-socket-label.so')],check=True)
print(R/'leica-loader')
