import frida, time, os, sys

BASE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(BASE, 'ssl_spawn.js')
CAPTURE = os.path.join(BASE, 'ssl_capture.txt')
STOP = os.path.join(BASE, 'ssl_stop')
LIFETIME = 120


def main():
    device = frida.get_usb_device()
    pid = device.spawn(['org.xbet.client1'])
    print('SPAWNED pid=%d' % pid, flush=True)
    session = device.attach(pid)
    with open(SCRIPT, 'r', encoding='utf-8') as f:
        src = f.read()
    script = session.create_script(src)

    cap = open(CAPTURE, 'w', encoding='utf-8')

    def on_message(payload, data):
        if payload.get('type') == 'send':
            d = payload.get('payload', {})
            t = d.get('t')
            txt = str(d.get('d'))
            line = '%s %s' % (t, txt)
            print(line[:300], flush=True)
            cap.write(line + '\n')
            cap.flush()
        else:
            print(payload, flush=True)
            cap.write(str(payload) + '\n')
            cap.flush()

    script.on('message', on_message)
    script.load()
    device.resume(pid)
    print('RESUMED, capturing for %ds (stop file: %s)' % (LIFETIME, STOP), flush=True)

    end = time.time() + LIFETIME
    try:
        while time.time() < end:
            if os.path.exists(STOP):
                break
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        cap.close()
        try:
            session.detach()
        except Exception:
            pass
    print('DONE', flush=True)


if __name__ == '__main__':
    main()