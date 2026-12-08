> Withdrawn: 390 inherits the multi-device native loader failure; use the 391 experimental source instead.

# 390 跨设备启动实验修复

增量基线为 `../release389-source`，仅包含390实际改动的 App 源文件、模块 action、测试、构建脚本和收据。按当前相机实际 UID 和缓存目录所有者校验，不再固定开发机 UID；模块服务处于 stopped 时允许通过模块操作请求重新启动。保留包名、文件身份、路径和权限检查。

回传设备尚未验证390；启动页症状的具体触发条件仍需核实。389 M9虚化 RAW 附件缺失仍未修复，其他三机未实机验证。快照不含原厂二进制及私钥，构建需要原工程输入。
