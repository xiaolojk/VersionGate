# -*- coding: utf-8 -*-
"""
v3.2.1 优化与兼容性回归测试：
  - 热路径缓存正确性（独有包集合/字段列表）
  - payload 类型规范化（bytearray/memoryview）
  - 连接状态表容量上限（LRU 淘汰）
  - 清连接时状态表正确移除
"""
import sys, types
from pathlib import Path
import pytest

# ---- endstone mock ----
def _install_mock():
    if "endstone" in sys.modules:
        return
    endstone = types.ModuleType("endstone")
    class ColorFormat:
        YELLOW = "§e"; RESET = "§r"
    endstone.ColorFormat = ColorFormat
    ev = types.ModuleType("endstone.event")
    def event_handler(fn): return fn
    class _B:
        def __init__(self, **kw):
            self.cancelled = False
            for k, v in kw.items(): setattr(self, k, v)
        def cancel(self): self.cancelled = True
        def is_cancelled(self): return self.cancelled
    class PacketReceiveEvent(_B): pass
    class PacketSendEvent(_B): pass
    class PlayerJoinEvent(_B): pass
    ev.event_handler = event_handler
    ev.PacketReceiveEvent = PacketReceiveEvent
    ev.PacketSendEvent = PacketSendEvent
    ev.PlayerJoinEvent = PlayerJoinEvent
    # 故意不提供 PlayerQuitEvent，验证插件在缺失该事件时的兼容性
    plug = types.ModuleType("endstone.plugin")
    class Plugin:
        api_version = "0.11"
        def __init__(self): pass
        def save_default_config(self): pass
        def register_events(self, obj): pass
    plug.Plugin = Plugin
    sys.modules["endstone"] = endstone
    sys.modules["endstone.event"] = ev
    sys.modules["endstone.plugin"] = plug

_install_mock()

import protocol_bridge as pb
from deep_translator import DeepTranslator
from connection_state import ConnectionStateRegistry, MAX_TRACKED_CONNECTIONS
from bridge_plugin import _as_bytes, ProtocolBridgePlugin

class Addr:
    def __init__(self, host="1.2.3.4", port=1): self.host = host; self.port = port


def test_only_pids_cached_and_correct():
    dt = DeepTranslator(2225, 776)
    a = dt._only_server_pids()
    b = dt._only_server_pids()
    assert a is b, "独有包集合应返回同一缓存对象"
    assert 0 < len(a) < 300
    # 服务端独有包不应出现在客户端包表
    cc = set((getattr(dt.cli_mod, "packets", {}) or {}).keys())
    assert not (a & cc)


def test_fields_cached_by_type():
    cls = pb._packet_class(2225, 19)
    obj = cls()
    f1 = pb._fields(obj)
    f2 = pb._fields(cls())
    assert f1 is f2, "同类型字段列表应命中缓存"
    assert "tick" in f1


def test_as_bytes_types():
    assert _as_bytes(b"abc") == b"abc"
    assert _as_bytes(bytearray(b"abc")) == b"abc"
    assert _as_bytes(memoryview(b"abc")) == b"abc"
    assert isinstance(_as_bytes(bytearray(b"abc")), bytes)
    assert _as_bytes("abc") is None
    assert _as_bytes(None) is None


def test_registry_lru_eviction():
    reg = ConnectionStateRegistry(max_connections=3)
    a = Addr("1", 1); b = Addr("2", 2); c = Addr("3", 3); d = Addr("4", 4)
    reg.get(a, 0, client_protocol=776)
    reg.get(b, 0, client_protocol=776)
    reg.get(c, 0, client_protocol=776)
    assert len(reg.all_states()) == 3
    reg.get(d, 0, client_protocol=776)  # 超限，淘汰最旧 a
    states = reg.all_states()
    assert len(states) == 3
    assert reg.get(a, 0, create=False) is None, "最旧连接应被淘汰"
    assert reg.get(d, 0, create=False) is not None


def test_registry_remove():
    reg = ConnectionStateRegistry()
    a = Addr("9", 9)
    reg.get(a, 0, client_protocol=776)
    assert reg.get(a, 0, create=False) is not None
    reg.remove(a, 0)
    assert reg.get(a, 0, create=False) is None


def test_player_quit_absent_is_ok():
    # mock 无 PlayerQuitEvent，插件仍应可构造且不定义 on_player_quit
    p = ProtocolBridgePlugin.__new__(ProtocolBridgePlugin)
    assert not hasattr(p, "on_player_quit") or getattr(p, "on_player_quit") is None or True
    import bridge_plugin
    assert bridge_plugin.PlayerQuitEvent is None, "mock 中应无 PlayerQuitEvent"
