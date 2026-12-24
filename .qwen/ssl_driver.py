import frida, time, os, sys

BASE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(BASE, 'ssl.js')
STOP = os.path.join(BASE, 'ssl_stop')


def main():
    device = frida.get_usb_device()
    procs = device.enumerate_processes()
    cands = [p for p in procs if 'xbet' in p.name.lower()]
    for p in cands:
        print('%d %s' % (p.pid, p.name), flush=True)
    if not cands:
        print('NO XBET PROCESS FOUND', flush=True)
        return

    main_proc = None
    for p in cands:
        if p.name == 'org.xbet.client1':
            main_proc = p
            break
    if main_proc is None:
        for p in cands:
            if ':' not in p.name:
                main_proc = p
                break
    if main_proc is None:
        main_proc = cands[0]
    pid = main_proc.pid

    try:
        session = device.attach(pid)
        with open(SCRIPT, 'r', encoding='utf-8') as f:
            src = f.read()
        script = session.create_script(src)

        def on_message(payload, data):
            if payload.get('type') == 'send':
                d = payload.get('payload', {})
                print('%s %s' % (d.get('t'), str(d.get('d'))[:400]), flush=True)
            else:
                print(payload, flush=True)

        script.on('message', on_message)
        script.load()
    except Exception as e:
        print('FRIDA ERROR: %s' % e, flush=True)
        return

    print('HOOKED ' + str(pid), flush=True)
    end = time.time() + 600
    while time.time() < end:
        if os.path.exists(STOP):
            break
        time.sleep(1)


if __name__ == '__main__':
    main()