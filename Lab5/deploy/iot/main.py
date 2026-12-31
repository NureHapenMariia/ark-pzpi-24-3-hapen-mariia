import argparse
import sys

from iot import config as cfgmod
from iot.client import IoTClient


def main():
    p = argparse.ArgumentParser(description="Lada IoT-клієнт")
    sub = p.add_subparsers(dest="cmd")
    sub.add_parser("show", help="показати конфігурацію")
    s = sub.add_parser("set", help="змінити параметр")
    s.add_argument("key")
    s.add_argument("value")
    sub.add_parser("reset", help="параметри за замовчуванням")
    r = sub.add_parser("run", help="запустити клієнт")
    r.add_argument("--cycles", type=int, default=None)
    sub.add_parser("restart", help="перезавантаження: перечитати конфіг і відправити буфер")
    a = p.parse_args()

    if a.cmd == "show":
        c = cfgmod.load()
        print({**c.__dict__, "api_key": "***" if c.api_key else ""})
    elif a.cmd == "set":
        try:
            c = cfgmod.set_param(cfgmod.load(), a.key, a.value)
        except ValueError as e:
            print("Помилка:", e)
            sys.exit(1)
        cfgmod.save(c)
        print("Збережено:", a.key, "=", a.value)
    elif a.cmd == "reset":
        cfgmod.reset()
        print("Відновлено значення за замовчуванням (ключ і сесію збережено)")
    elif a.cmd == "restart":
        print("Перезавантаження...")
        IoTClient(cfgmod.load()).flush()
    elif a.cmd == "run":
        c = cfgmod.load()
        if not c.api_key or not c.session_id:
            print("Спочатку задайте api_key і session_id (команда set)")
            sys.exit(1)
        IoTClient(c).run(a.cycles)
    else:
        p.print_help()


if __name__ == "__main__":
    main()