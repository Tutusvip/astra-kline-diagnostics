"""
Interface grafica (CustomTkinter) para o Astra K-Line Diagnostics.
Conecta, alterna entre modulos e mostra o trafego TX/RX em tempo real.
"""

import queue
import threading

import customtkinter as ctk

from astra_kline import protocol, remote_pairing, security_access, services
from astra_kline.ecu_sim import SimulatedECU
from astra_kline.framing import KWP2000Frame
from astra_kline.logging_transport import LoggingTransport
from astra_kline.security_access import XorSeedKeyAlgorithm
from astra_kline.transport import RealSerialTransport, SimulatedTransport
from gui.reference import open_reference_window

MODULE_ADDRESSES = {"motor": 0x01, "alarme": 0xD0, "imobilizador": 0x11}


class AstraApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Astra G K-Line Diagnostics")
        self.geometry("900x600")

        self._transport = None
        self._codec = None
        self._traffic_queue: queue.Queue[str] = queue.Queue()
        self._output_queue: queue.Queue[str] = queue.Queue()

        self._build_widgets()
        self._poll_job = self.after(100, self._poll_queues)

    def destroy(self) -> None:
        if self._poll_job is not None:
            try:
                self.after_cancel(self._poll_job)
            except Exception:
                pass
            self._poll_job = None
        super().destroy()

    def _build_widgets(self) -> None:
        conn_frame = ctk.CTkFrame(self)
        conn_frame.pack(fill="x", padx=10, pady=10)

        self.sim_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(conn_frame, text="Modo simulado", variable=self.sim_var).pack(side="left", padx=5)

        self.port_entry = ctk.CTkEntry(conn_frame, placeholder_text="COM3")
        self.port_entry.pack(side="left", padx=5)

        self.module_var = ctk.StringVar(value="motor")
        ctk.CTkOptionMenu(conn_frame, values=list(MODULE_ADDRESSES.keys()), variable=self.module_var).pack(
            side="left", padx=5
        )

        self.connect_button = ctk.CTkButton(conn_frame, text="Conectar", command=self._on_connect_clicked)
        self.connect_button.pack(side="left", padx=5)

        self.status_label = ctk.CTkLabel(conn_frame, text="Desconectado")
        self.status_label.pack(side="left", padx=15)

        ctk.CTkButton(
            conn_frame, text="Referencia", command=self._on_reference_clicked, fg_color="gray30"
        ).pack(side="right", padx=5)

        actions_frame = ctk.CTkFrame(self)
        actions_frame.pack(fill="x", padx=10, pady=(0, 10))
        self.action_buttons: list[ctk.CTkButton] = []

        actions = [
            ("Ler ECU ID", self._on_read_ecu_id_clicked),
            ("Ler DTCs", self._on_read_dtcs_clicked),
            ("Limpar DTCs", self._on_clear_dtcs_clicked),
            ("Pareamento", self._on_pair_clicked),
        ]
        for label, handler in actions:
            button = ctk.CTkButton(actions_frame, text=label, command=handler, state="disabled")
            button.pack(side="left", padx=5)
            self.action_buttons.append(button)

        body = ctk.CTkFrame(self)
        body.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        output_frame = ctk.CTkFrame(body)
        output_frame.pack(side="left", fill="both", expand=True, padx=(0, 5))
        ctk.CTkLabel(output_frame, text="Resultados").pack(anchor="w")
        self.output_box = ctk.CTkTextbox(output_frame, state="disabled")
        self.output_box.pack(fill="both", expand=True)

        traffic_frame = ctk.CTkFrame(body)
        traffic_frame.pack(side="left", fill="both", expand=True, padx=(5, 0))
        ctk.CTkLabel(traffic_frame, text="Trafego (sniffer)").pack(anchor="w")
        self.traffic_box = ctk.CTkTextbox(traffic_frame, state="disabled")
        self.traffic_box.pack(fill="both", expand=True)

    # ---- filas / thread principal ----

    def _poll_queues(self) -> None:
        while not self._traffic_queue.empty():
            self._append_text(self.traffic_box, self._traffic_queue.get_nowait())
        while not self._output_queue.empty():
            self._append_text(self.output_box, self._output_queue.get_nowait())
        self._poll_job = self.after(100, self._poll_queues)

    def _append_text(self, box: ctk.CTkTextbox, line: str) -> None:
        box.configure(state="normal")
        box.insert("end", line + "\n")
        box.see("end")
        box.configure(state="disabled")

    def _on_transport_log(self, direction: str, data: bytes) -> None:
        self._traffic_queue.put(f"{direction} -> {data.hex(' ').upper()}")

    # ---- conexao ----

    def _on_connect_clicked(self) -> None:
        if self._transport is not None:
            self._disconnect()
            return
        threading.Thread(target=self._connect_worker, daemon=True).start()

    def _connect_worker(self) -> None:
        module = self.module_var.get()
        target_address = MODULE_ADDRESSES[module]

        if self.sim_var.get():
            codec = KWP2000Frame(target_address=target_address)
            ecu = SimulatedECU(codec=codec, kb1=0x6B, kb2=0x8F, target_address=target_address)
            inner_transport = SimulatedTransport(ecu)
        else:
            port = self.port_entry.get() or "COM3"
            inner_transport = RealSerialTransport(port=port)

        transport = LoggingTransport(inner_transport, self._on_transport_log)
        transport.open()

        try:
            info = protocol.slow_5baud_init(transport, target_address=target_address)
            codec = protocol.make_codec(info, target_address=target_address)
        except Exception as err:
            self._output_queue.put(f"[-] Falha ao conectar: {err}")
            transport.close()
            return

        self._transport = transport
        self._codec = codec
        self._output_queue.put(f"[+] Conectado ao modulo '{module}': protocolo {info.kind.value}")
        self.after(0, self._on_connected)

    def _on_connected(self) -> None:
        self.status_label.configure(text="Conectado")
        self.connect_button.configure(text="Desconectar")
        for button in self.action_buttons:
            button.configure(state="normal")

    def _disconnect(self) -> None:
        if self._transport is not None:
            self._transport.close()
        self._transport = None
        self._codec = None
        self.status_label.configure(text="Desconectado")
        self.connect_button.configure(text="Conectar")
        for button in self.action_buttons:
            button.configure(state="disabled")

    # ---- acoes ----

    def _run_in_background(self, fn) -> None:
        threading.Thread(target=fn, daemon=True).start()

    def _on_read_ecu_id_clicked(self) -> None:
        self._run_in_background(self._read_ecu_id_worker)

    def _read_ecu_id_worker(self) -> None:
        try:
            ecu_id = services.read_ecu_id(self._transport, self._codec)
            self._output_queue.put(f"[+] Identificacao do modulo: {ecu_id}")
        except Exception as err:
            self._output_queue.put(f"[-] Erro ao ler identificacao: {err}")

    def _on_read_dtcs_clicked(self) -> None:
        self._run_in_background(self._read_dtcs_worker)

    def _read_dtcs_worker(self) -> None:
        try:
            dtcs = services.read_dtcs(self._transport, self._codec)
            if dtcs:
                for dtc in dtcs:
                    self._output_queue.put(f"[+] DTC: {dtc.code} (status 0x{dtc.status:02X})")
            else:
                self._output_queue.put("[+] Nenhum DTC encontrado.")
        except Exception as err:
            self._output_queue.put(f"[-] Erro ao ler DTCs: {err}")

    def _on_clear_dtcs_clicked(self) -> None:
        self._run_in_background(self._clear_dtcs_worker)

    def _clear_dtcs_worker(self) -> None:
        try:
            services.clear_dtcs(self._transport, self._codec)
            self._output_queue.put("[+] DTCs limpos com sucesso.")
        except Exception as err:
            self._output_queue.put(f"[-] Erro ao limpar DTCs: {err}")

    def _on_pair_clicked(self) -> None:
        self._run_in_background(self._pair_worker)

    def _pair_worker(self) -> None:
        algorithm = XorSeedKeyAlgorithm(0xFF)
        try:
            seed = security_access.request_seed(self._transport, self._codec)
            self._output_queue.put(f"[+] Seed recebido: {seed.hex(' ').upper()}")
            key = algorithm.compute_key(seed)
            self._output_queue.put(f"[+] Key calculada (XOR placeholder): {key.hex(' ').upper()}")
            security_access.send_key(self._transport, self._codec, 0x02, key)
            self._output_queue.put("[+] Security Access concluido.")
            remote_pairing.learn_new_key(self._transport, self._codec)
            self._output_queue.put("[+] Pareamento concluido.")
        except Exception as err:
            self._output_queue.put(f"[-] Erro no pareamento: {err}")

    # ---- referencia ----

    def _on_reference_clicked(self):
        return open_reference_window(self)
