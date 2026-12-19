#!/usr/bin/env python3
"""Cliente MeshCore para o Arduino LoRa: RX ASCII/UTF-8 e TX LOAD/TX."""
import argparse
import queue
import re
import shutil
import subprocess
import threading
import time
import unicodedata
from datetime import datetime
import tkinter as tk
from tkinter import ttk
from tkinter.scrolledtext import ScrolledText


def normal(text):
    return ''.join(c for c in unicodedata.normalize('NFKD', text.casefold())
                   if not unicodedata.combining(c))


def is_for_me(text, sender, aliases):
    author, sep, body = text.partition(':')
    if not sep or normal(author.strip()) in {normal(sender), *map(normal, aliases)}:
        return False
    body = normal(body)
    return any(re.search(r'(?<!\w)' + re.escape(normal(a)) + r'(?!\w)', body)
               for a in aliases if a.strip())


class RxParser:
    def __init__(self, sender, aliases):
        self.sender, self.aliases = sender, aliases
        self.block = None

    def feed(self, line):
        line = re.sub(r'^\d\d:\d\d:\d\d\.\d+\s*->\s*', '', line).strip()
        n = normal(line)
        if 'mensagem public' in n or 'nossa mensagem retransmitida' in n:
            self.block = {'kind': 'relay' if 'retransmitida' in n else 'message',
                          'direct': 'para ti' in n or 'para mim' in n, 'meta': {}, 'text': ''}
            return None
        b = self.block
        if b is None:
            return None
        if not line:
            return None
        if set(line) <= {'=', '-'}:
            if b['text'] or b['meta']:
                self.block = None
                return b
            return None
        key, sep, value = line.partition(':')
        if sep:
            k = normal(key.strip())
            if k in {'saltos', 'rssi', 'snr', 'cfo', 'caminho', 'retransmissoes recebidas'}:
                b['meta'][k] = value.strip()
            elif not b['text'] and b['kind'] == 'message':
                b['text'] = line
        return None


class Radio(threading.Thread):
    def __init__(self, port, baud, events, commands, stop, all_command):
        super().__init__(daemon=True)
        self.port, self.baud = port, baud
        self.events, self.commands, self.stop = events, commands, stop
        self.all_command = all_command
        self.state = None
        self.deadline = 0
        self.expected_bytes = 0
        self.status_timestamp = None
        self.status_deadline = 0
        self.restore_mode = 'ALL'

    def emit(self, kind, value):
        self.events.put((kind, value))

    def write(self, s, command):
        s.write((command + '\n').encode('ascii'))

    def process_line(self, s, line):
        self.emit('rx', line)
        n = normal(line)

        if self.status_timestamp is not None and line.strip().startswith('HEX:'):
            try:
                from src.repeater_status import decode_response
                raw = bytes.fromhex(line.strip()[4:].strip())
                report = decode_response(raw, self.status_timestamp)
                if report is not None:
                    self.emit('repeater_report', report)
                    self.end_status(s)
                    return
            except Exception as exc:
                self.emit('info', f'Erro no relatório: {exc}')
                self.end_status(s)
                return

        if self.state == 'load':
            ack = re.search(r'mensagem carregada\s*:\s*(\d+)\s*bytes', n)
            if ack:
                if int(ack.group(1)) != self.expected_bytes:
                    self.finish('LOAD: tamanho inesperado. TX cancelado.')
                    return
                self.write(s, 'TX')
                self.state, self.deadline = 'tx', time.monotonic() + 20
                self.emit('info', 'Pacote carregado; TX solicitado.')
            elif 'erro' in n or 'invalido' in n or 'invalid' in n:
                self.finish('O Arduino rejeitou o LOAD. TX cancelado.')
        elif self.state == 'tx':
            if 'tx concluido' in n or 'tx completed' in n:
                self.finish('TX concluído localmente. A aguardar retransmissão.')
            elif 'erro' in n or 'tx falhou' in n:
                self.finish('Erro de TX comunicado pelo Arduino.')

    def finish(self, msg):
        self.state = None
        self.emit('info', msg)
        if self.status_timestamp is None:
            self.emit('ready', True)

    def end_status(self, s):
        self.write(s, self.restore_mode)
        self.status_timestamp = None
        self.state = None
        self.emit('ready', True)

    def run(self):
        try:
            import serial
            with serial.Serial(self.port, self.baud, timeout=0.1, write_timeout=1,
                               exclusive=True) as s:
                self.emit('connected', True)
                self.emit('info', f'Ligado a {self.port} / {self.baud} baud.')
                buf = bytearray()
                setup_at = time.monotonic() + 2
                while not self.stop.is_set():
                    if setup_at and time.monotonic() >= setup_at:
                        if self.all_command:
                            self.write(s, self.all_command)
                        self.write(s, 'STATUS')
                        setup_at = 0
                        self.emit('ready', True)
                    try:
                        action, value = self.commands.get_nowait()
                    except queue.Empty:
                        action = None
                    if action == 'repeater_status':
                        try:
                            from src.repeater_status import build_request
                            self.restore_mode = value
                            timestamp, packet = build_request()
                            self.status_timestamp = timestamp
                            self.status_deadline = time.monotonic() + 40
                            self.write(s, 'DEBUG')
                            self.expected_bytes = len(packet)
                            self.write(s, 'LOAD ' + packet.hex().upper())
                            self.state = 'load'
                            self.deadline = time.monotonic() + 5
                        except Exception as exc:
                            self.emit('info', f'Estado do repetidor: {exc}')
                            self.end_status(s)
                    elif action == 'packet':
                        if self.state:
                            self.emit('info', 'Já existe um envio em curso.')
                        else:
                            self.expected_bytes = len(value)
                            self.write(s, 'LOAD ' + value.hex().upper())
                            self.state, self.deadline = 'load', time.monotonic() + 5
                    elif action == 'command':
                        if self.state:
                            self.emit('info', 'Aguarda o fim do TX antes de enviar comandos.')
                        else:
                            self.write(s, value)
                    if self.status_timestamp is not None and time.monotonic() > self.status_deadline:
                        self.emit('info', 'Repetidor: sem resposta válida.')
                        self.end_status(s)

                    if self.state and time.monotonic() > self.deadline:
                        if self.state == 'load':
                            self.finish('Sem confirmação de LOAD. TX não enviado.')
                        else:
                            self.finish('Sem confirmação de TX. Não será repetido automaticamente.')
                    buf.extend(s.read(s.in_waiting or 1))
                    while b'\n' in buf:
                        raw, _, remainder = buf.partition(b'\n')
                        buf = bytearray(remainder)
                        self.process_line(s, raw.decode('utf-8', errors='replace').rstrip('\r'))
                    if len(buf) > 65536:
                        buf.clear()
                        self.emit('info', 'Linha série demasiado longa; descartada.')
        except Exception as exc:
            self.emit('info', f'Ligação série: {exc}')
        finally:
            self.emit('connected', False)


class Client:
    def __init__(self, root, args):
        self.root, self.args = root, args
        self.events, self.commands = queue.Queue(), queue.Queue()
        self.stop = threading.Event()
        self.radio = None
        self.connected = False
        self.ready = False
        self.encoding = False
        self.parser = RxParser(args.name, args.alias or ['Vitor', 'CT1ESL', args.name])
        root.title('MeshCore — ' + args.name)
        root.geometry('920x680')
        top = ttk.Frame(root, padding=8)
        top.pack(fill='x')
        ttk.Label(top, text=f'{args.name}  |  {args.port}  |  Public').pack(side='left')
        self.status = ttk.Label(top, text='Desligado')
        self.status.pack(side='right')
        bar = ttk.Frame(root, padding=(8, 0, 8, 8))
        bar.pack(fill='x')
        self.connect_button = ttk.Button(bar, text='Ligar', command=self.toggle)
        self.connect_button.pack(side='left')
        for title, cmd in [('Todas', args.all_command or 'ALL'), ('Só para mim', 'ME'), ('Estado', 'STATUS')]:
            ttk.Button(bar, text=title, command=lambda c=cmd: self.command(c)).pack(side='left', padx=4)
        self.repeater_button = ttk.Button(
            bar, text='Estado do repetidor',
            command=self.request_repeater, state='disabled')
        self.repeater_button.pack(side='left', padx=4)

        self.sound = tk.BooleanVar(value=True)
        self.debug = tk.BooleanVar(value=False)
        self.only_me = False
        self.seen = {}
        self.reply_records = {}
        self.reply_target = None
        self.location = 'Parede'
        self.last_tx = None
        self.relay_count = 0
        ttk.Checkbutton(bar, text='Debug', variable=self.debug).pack(side='right', padx=8)
        ttk.Checkbutton(bar, text='Alerta sonoro', variable=self.sound).pack(side='right')
        self.log = ScrolledText(root, wrap='word', state='disabled', font=('Monospace', 11))
        self.log.pack(fill='both', expand=True, padx=8)
        self.reply_menu = tk.Menu(root, tearoff=0)
        self.reply_menu.add_command(
            label='Responder',
            command=lambda: self.prepare_reply(False))
        self.reply_menu.add_command(
            label='Responder com relatório',
            command=lambda: self.prepare_reply(True))
        self.log.bind('<Button-3>', self.show_reply_menu)
        self.log.tag_config('message', foreground='#17689b')
        self.log.tag_config('mention', foreground='#b54a00', background='#fff1c7')
        self.log.tag_config('alert', foreground='#b54a00', background='#fff1c7')
        self.log.tag_config('info', foreground='#646464')
        self.log.tag_config('tx', foreground='#18783a')
        lower = ttk.Frame(root, padding=8)
        lower.pack(fill='x')
        self.entry = ttk.Entry(lower, font=('Sans', 12))
        self.entry.pack(side='left', fill='x', expand=True)
        self.entry.bind('<Return>', lambda e: self.send())
        self.send_button = ttk.Button(lower, text='Enviar', command=self.send, state='disabled')
        self.send_button.pack(side='left', padx=(8, 0))
        root.protocol('WM_DELETE_WINDOW', self.close)
        self.root.after(70, self.poll)
        self.toggle()
        self.entry.focus_set()

    def append(self, text, tag='normal'):
        self.log.configure(state='normal')
        self.log.insert('end', datetime.now().strftime('%H:%M:%S') + '  ' + text + '\n', tag)
        self.log.see('end')
        self.log.configure(state='disabled')

    def toggle(self):
        if self.radio and self.radio.is_alive():
            self.stop.set()
            self.ready = False
            self.update_button()
            return
        self.stop = threading.Event()
        self.commands = queue.Queue()
        self.radio = Radio(self.args.port, self.args.baud, self.events, self.commands, self.stop, self.args.all_command)
        self.connect_button.configure(text='Desligar')
        self.status.configure(text='A ligar...')
        self.radio.start()

    def command(self, value):
        if self.connected and self.ready and not self.encoding:
            self.commands.put(('command', value))
            if value in ('ME', self.args.all_command or 'ALL'):
                self.only_me = value == 'ME'
                self.append('Modo: ' + ('Só para mim' if self.only_me else 'Todas'), 'info')
        else:
            self.append('Ligação indisponível ou TX em curso.', 'info')

    def send(self):
        text = self.entry.get().strip()
        if not text or not self.connected or not self.ready or self.encoding:
            return
        self.encoding = True
        self.ready = False
        self.update_button()
        self.entry.delete(0, 'end')
        q = self.commands
        def encode():
            try:
                from src.meshcore_protocol import encode_message
                packet = encode_message(text, self.args.name, 'Public')
                if not 2 <= len(packet) <= 255:
                    raise ValueError('Pacote fora do limite LoRa (255 bytes).')
                self.events.put(('encoded', (q, text, packet)))
            except Exception as exc:
                self.events.put(('encode_error', (q, text, str(exc))))
        threading.Thread(target=encode, daemon=True).start()

    def request_repeater(self):
        if not self.connected or not self.ready or self.encoding:
            return

        self.ready = False
        self.update_button()
        self.append('A solicitar estado do repetidor E51C73...', 'info')
        mode = 'ME' if self.only_me else (self.args.all_command or 'ALL')
        self.commands.put(('repeater_status', mode))

    def show_repeater_report(self, r):
        win = tk.Toplevel(self.root)
        win.title('Estado do repetidor E51C73')
        win.geometry('460x490')

        frame = ttk.Frame(win, padding=18)
        frame.pack(fill='both', expand=True)

        ttk.Label(frame, text='REPETIDOR E51C73',
                  font=('Sans', 16, 'bold')).pack()

        ttk.Label(frame, text='Online — resposta autenticada').pack(pady=5)

        ttk.Label(frame, text=f"{r['battery_v']:.3f} V",
                  font=('Sans', 28, 'bold')).pack(pady=10)

        rows = [
            ('Tempo de funcionamento', str(r['uptime']) + ' s'),
            ('Pacotes recebidos', r['rx']),
            ('Pacotes transmitidos', r['tx']),
            ('Duplicados FLOOD', r['flood_duplicates']),
            ('Mensagens em fila', r['queue']),
            ('Tempo de emissão', str(r['tx_air_seconds']) + ' s'),
            ('RSSI do pedido', str(r['rssi']) + ' dBm'),
            ('SNR do pedido', str(r['snr']) + ' dB'),
            ('Saltos do pedido', r['request_hops']),
            ('Saltos da resposta', r['response_hops']),
        ]

        for label, value in rows:
            row = ttk.Frame(frame)
            row.pack(fill='x', pady=4)
            ttk.Label(row, text=label).pack(side='left')
            ttk.Label(row, text=str(value)).pack(side='right')

        ttk.Button(frame, text='Fechar',
                   command=win.destroy).pack(pady=12)

    def update_button(self):
        self.repeater_button.configure(
            state='normal' if self.connected and self.ready
            and not self.encoding else 'disabled')
        self.send_button.configure(state='normal' if self.connected and self.ready and not self.encoding else 'disabled')

    def alert(self):
        if not self.sound.get():
            return
        sound = '/usr/share/sounds/freedesktop/stereo/complete.oga'
        import os
        if shutil.which('paplay') and os.path.isfile(sound):
            try:
                subprocess.Popen(['bash', '-c',
                    'for i in 1 2 3; do paplay "$1"; sleep 0.15; done',
                    'alert', sound], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return
            except OSError:
                pass
        self.root.bell()

    def update_line(self, mark, text, tag):
        self.log.configure(state='normal')
        self.log.delete(mark, mark + ' lineend')
        self.log.insert(mark, text, tag)
        self.log.configure(state='disabled')

    def record(self, text, tag):
        mark = 'msg_' + str(time.monotonic_ns())
        self.log.mark_set(mark, 'end-1c')
        self.log.mark_gravity(mark, 'left')
        self.append(text, tag)
        return mark

    def display_block(self, b):
        m = b['meta']
        now = time.monotonic()
        if b['kind'] == 'relay':
            self.relay_count += 1
            if self.last_tx:
                stamp, text, mark = self.last_tx
                self.update_line(mark, stamp + '  TX: ' + text + '  ✓ Retransmissões: ' +
                                 m.get('retransmissoes recebidas', str(self.relay_count)) +
                                 ' | ' + m.get('caminho', '?') + ' | ' + m.get('rssi', '?'), 'tx')
            else:
                self.append('Retransmissão confirmada: ' + m.get('caminho', '?'), 'tx')
            return
        text = b['text']
        if not text:
            return
        author = normal(text.partition(':')[0].strip())
        if author in {normal(self.args.name), *map(normal, self.parser.aliases)}:
            return
        mention = b['direct'] or is_for_me(text, self.args.name, self.parser.aliases)
        if self.only_me and not mention:
            return
        self.seen = {k:v for k,v in self.seen.items() if now-v[0] < 180}
        key = text.strip()
        sender, sep, body = text.partition(':')
        if sep and sender.strip():
            text = '@[' + sender.strip() + ']:' + body
        tag = 'mention' if mention else 'message'
        details = ' | '.join(m[k] for k in ('rssi', 'snr') if k in m)
        if 'saltos' in m:
            details += ' | Saltos: ' + m['saltos']
        suffix = '  [' + details + ']' if details else ''
        if key in self.seen:
            _, mark, stamp, count = self.seen[key]
            count += 1
            self.update_line(mark, stamp + '  ' + text + suffix + '  (RX ×' + str(count) + ')', tag)
        else:
            stamp = datetime.now().strftime('%H:%M:%S')
            count = 1
            mark = self.record(text + suffix, tag)
            if mention:
                self.alert()
        self.seen[key] = (now, mark, stamp, count)
        self.reply_records[mark] = (sender.strip(), dict(m))

    def show_reply_menu(self, event):
        line = self.log.index(
            f'@{event.x},{event.y} linestart')
        self.reply_target = None

        for mark, data in self.reply_records.items():
            if self.log.compare(mark, '==', line):
                self.reply_target = data
                break

        if self.reply_target:
            try:
                self.reply_menu.tk_popup(
                    event.x_root, event.y_root)
            finally:
                self.reply_menu.grab_release()

    def prepare_reply(self, report=False):
        if not self.reply_target:
            return

        sender, meta = self.reply_target
        text = f'@[{sender}] '

        if report:
            text += f'Recebido em {self.location}'
            if 'saltos' in meta:
                text += ', ' + meta['saltos'] + ' saltos'
            if 'rssi' in meta:
                text += ', RSSI ' + meta['rssi']
            if 'snr' in meta:
                text += ', SNR ' + meta['snr']
            text += '. 73!'

        self.entry.delete(0, 'end')
        self.entry.insert(0, text)
        self.entry.focus_set()
        self.entry.icursor('end')

    def poll(self):
        for _ in range(250):
            try:
                kind, value = self.events.get_nowait()
            except queue.Empty:
                break
            if kind == 'rx':
                block = self.parser.feed(value)

                if block:
                    self.display_block(block)

                n = normal(value.strip())

                status_line = (
                    n.startswith((
                        'modo:',
                        'rx ativo',
                        '869.61875 mhz',
                        'mensagem carregada:',
                        'retransmissoes recebidas:'
                    ))
                )

                if self.debug.get() or status_line:
                    self.append(value, 'info')
            elif kind == 'repeater_report':
                self.show_repeater_report(value)
                self.append('Relatório do repetidor recebido.', 'info')
            elif kind == 'info':
                if self.debug.get() or not value.startswith(('Pacote carregado;', 'TX concluído localmente.')):
                    self.append(value, 'info')
            elif kind == 'connected':
                self.connected = value
                self.status.configure(text='Ligado' if value else 'Desligado')
                self.connect_button.configure(text='Desligar' if value else 'Ligar')
                if not value:
                    self.ready = False
            elif kind == 'ready':
                self.ready = value
            elif kind in ('encoded', 'encode_error'):
                q, text, result = value
                self.encoding = False
                if kind == 'encoded' and q is self.commands and self.connected and not self.stop.is_set():
                    self.relay_count = 0
                    self.last_tx = (datetime.now().strftime('%H:%M:%S'), text, self.record('TX: ' + text + '  (a aguardar retransmissão)', 'tx'))
                    q.put(('packet', result))
                else:
                    self.append('Não enviado: ' + (result if kind == 'encode_error' else 'ligação mudou'), 'info')
                    if not self.entry.get():
                        self.entry.insert(0, text)
                    if q is self.commands:
                        self.ready = self.connected and not self.stop.is_set()
            self.update_button()
        self.root.after(70, self.poll)

    def close(self):
        self.stop.set()
        self.root.destroy()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--port', default='/dev/ttyACM0')
    p.add_argument('--baud', type=int, default=115200)
    p.add_argument('--name', default='Vitor CT1ESL')
    p.add_argument('--alias', action='append', help='Nome ou indicativo a detetar; repetível.')
    p.add_argument('--all-command', default='ALL', help='Comando do firmware para receber tudo.')
    args = p.parse_args()
    root = tk.Tk()
    Client(root, args)
    root.mainloop()


if __name__ == '__main__':
    main()
