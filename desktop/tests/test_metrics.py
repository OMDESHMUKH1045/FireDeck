from firedeck.metrics import (
    cpu_usage,
    parse_cpu,
    parse_df,
    parse_meminfo,
    parse_temperature,
    parse_uptime,
)


def test_parsers():
    assert parse_meminfo("MemTotal: 922268 kB\nMemAvailable: 202476 kB")["MemAvailable"] == 202476
    assert parse_cpu("cpu  10 0 5 85 0 0 0 0\ncpu0 5 0 2 42") == (100, 85)
    assert cpu_usage((100, 85), (200, 165)) == 20
    assert cpu_usage(None, (200, 165)) is None
    assert parse_df(
        "Filesystem 1K-blocks Used Available Use% Mounted on\n/dev/x 5222616 4069380 1029420 80% /data"
    ) == (5222616, 1029420)
    assert parse_temperature("45000") == 45
    assert parse_temperature("") is None
    assert parse_uptime("123.45 987.65") == 123.45
