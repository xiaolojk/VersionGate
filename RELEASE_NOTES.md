# v3.2.2 发行说明

本次在 v3.2.1（性能优化 + 兼容性加固）基础上，修复一处**生产环境发现的事件注册缺陷**。功能与 v3.2.0 一致，配置文件格式不变，可直接替换 wheel 升级。

## 性能优化

- **独有包集合缓存**：原实现每个游戏包都实时构造两个协议包表并做差集（实测约 5.7μs/包），改为实例启动时计算一次并缓存，读取降到约 0.06μs/次（约 100 倍）
- **字段列表缓存**：`dir()+getattr` 反射取字段列表（实测约 4.6μs/次）改为按包类缓存，约 0.09μs/次（约 50 倍）；以「类对象」为 key，避免不同协议同名类字段串用
- **包类/模块查找缓存**：`_packet_class`、`_module` 加 LRU 缓存，逐包热路径降为一次字典命中
- 实测全量测试耗时由 0.71s 降到 0.55s

## 兼容性加固

- **payload 类型规范化**：统一把 `event.payload` 的 `bytes / bytearray / memoryview` 转成 `bytes`，修复 bytearray 与 bytes 拼接时的 `TypeError`，适配不同 Endstone 版本的 payload 暴露差异
- **玩家退出清理连接状态**：新增 `PlayerQuitEvent` 清理（缺失该事件时自动降级，不影响导入）；客户端协议表与连接状态表均加容量上限（512）与 LRU 淘汰，修复长期使用内存无限增长的问题
- **StartGame 上下文提取更稳健**：nanobind enum 的 `value` 多取一层标量化，edge case 下字段提取更可靠
- **事件字段容错**：`event.address` 缺失等异常场景静默跳过，绝不阻断玩家连接
- **修复 `PlayerQuitEvent` 注册失败**（v3.2.2）：v3.2.1 新增的 `on_player_quit` 处理器参数缺少事件类型注解，Endstone 校验签名时判定无效导致该处理器未注册、退出清理未生效。已补上 `event: PlayerQuitEvent` 注解，并在服务器真实环境验证签名校验通过

## 修复验证（v3.2.2）

- 服务器真实 Endstone 0.11.16 环境模拟校验：修复后签名校验通过、旧版失败（根因确认）
- 部署后日志确认：`Enabling protocolbridge v3.2.2`、无 `invalid event handler signature` 报错

## 验证

- 110 项自动化测试全过（新增 6 项：缓存正确性、payload 类型、状态表淘汰与清理、无 PlayerQuitEvent 兼容性）
- wheel 安装、语法编译、导入链全部验证通过
- 测试数：104 → 110

## 其他

- 作者：橘子，MIT 开源
- 环境要求：Endstone、Python ≥ 3.12、`bedrock-protocol >= 0.5.1`
- 配置文件 `config.json` 无变化，升级无需改配置
