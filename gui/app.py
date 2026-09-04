"""
Interface grafica (CustomTkinter) para o Astra K-Line Diagnostics.
Conecta, alterna entre modulos e mostra o trafego TX/RX em tempo real.
"""

import queue
import sys
import threading
import time
from pathlib import Path
from tkinter import ttk

import customtkinter as ctk

from astra_kline import protocol, remote_pairing, security_access, services
from astra_kline.dtc_descriptions import describe_dtc
from astra_kline.ecu_sim import SimulatedECU
from astra_kline.framing import KWP2000Frame
from astra_kline.logging_transport import LoggingTransport
from astra_kline.module_scan import scan_modules
from astra_kline.security_access import available_algorithms
from astra_kline.transport import RealSerialTransport, SimulatedTransport
from astra_kline.vehicles import VEHICLE_PROFILES, get_profile
from gui.reference import open_reference_window

# Enquanto conectado, se nenhum TX/RX acontecer por esse tempo, a GUI envia um
# TesterPresent (Service 0x3E) sozinha para manter a sessao de diagnostico
# ativa -- sem isso, o modulo pode voltar ao modo normal apos P3max (~5s)
# de inatividade e a proxima acao falharia com timeout.
KEEPALIVE_IDLE_SECONDS = 3.0


def icon_path() -> str:
    """
    Caminho do icone da janela, tanto rodando de codigo-fonte quanto
    empacotado pelo PyInstaller (onde os arquivos ficam extraidos em
    sys._MEIPASS, preservando a mesma estrutura gui/assets/ configurada
    via --add-data em build_exe.ps1).
    """
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return str(Path(base) / "gui" / "assets" / "icon.ico")
    return str(Path(__file__).parent / "assets" / "icon.ico")


class AstraApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Astra G K-Line Diagnostics")
        self.geometry("1000x650")
        try:
            self.iconbitmap(icon_path())
        except Exception:
            pass  # sem icone customizado nao deve impedir a janela de abrir

        self._transport = None
        self._codec = None
        self._traffic_queue: queue.Queue[str] = queue.Queue()
        self._output_queue: queue.Queue[str] = queue.Queue()
        self._dtc_queue: queue.Queue[list] = queue.Queue()
        self._last_activity_at: float = time.monotonic()
        self._keepalive_in_flight = False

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

        self.vehicle_var = ctk.StringVar(value="astra_g")
        ctk.CTkOptionMenu(
            conn_frame,
            values=list(VEHICLE_PROFILES.keys()),
            variable=self.vehicle_var,
            command=self._on_vehicle_changed,
        ).pack(side="left", padx=5)

        self.module_var = ctk.StringVar(value="motor")
        self.module_menu = ctk.CTkOptionMenu(
            conn_frame, values=list(get_profile("astra_g").module_addresses.keys()), variable=self.module_var
        )
        self.module_menu.pack(side="left", padx=5)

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

        self.show_traffic_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            actions_frame,
            text="Mostrar sniffer",
            variable=self.show_traffic_var,
            command=self._on_toggle_traffic,
        ).pack(side="right", padx=5)

        # "fast" = Fast Init (ISO 14230-4), confirmado em campo para o motor
        # do Astra G em 04/09/2026. "slow" = 5-baud init (ISO 9141-2),
        # necessario para KW82 (Fast Init nao existe nesse protocolo).
        self.init_var = ctk.StringVar(value="fast")
        ctk.CTkOptionMenu(actions_frame, values=["fast", "slow"], variable=self.init_var, width=80).pack(
            side="right", padx=5
        )
        ctk.CTkLabel(actions_frame, text="Init:").pack(side="right", padx=(15, 0))

        actions = [
            ("Ler ECU ID", self._on_read_ecu_id_clicked),
            ("Ler DTCs", self._on_read_dtcs_clicked),
            ("Limpar DTCs", self._on_clear_dtcs_clicked),
            ("Parear Chave", self._on_pair_clicked),
        ]
        for label, handler in actions:
            button = ctk.CTkButton(actions_frame, text=label, command=handler, state="disabled")
            button.pack(side="left", padx=5)
            self.action_buttons.append(button)

        # Nao entra em action_buttons: funciona independente de estar
        # conectado, ja que abre/fecha seu proprio transporte por modulo.
        ctk.CTkButton(
            actions_frame, text="Escanear Todos", command=self._on_scan_all_clicked, fg_color="gray30"
        ).pack(side="left", padx=(15, 5))

        dtc_frame = ctk.CTkFrame(self)
        dtc_frame.pack(fill="x", padx=10, pady=(0, 10))
        ctk.CTkLabel(dtc_frame, text="DTCs (codigos de falha)").pack(anchor="w", padx=5)
        self._setup_dtc_table_style()
        self.dtc_table = ttk.Treeview(
            dtc_frame, columns=("code", "status", "description"), show="headings", height=4, style="Astra.Treeview"
        )
        self.dtc_table.heading("code", text="Codigo")
        self.dtc_table.heading("status", text="Status")
        self.dtc_table.heading("description", text="Descricao")
        self.dtc_table.column("code", width=100, anchor="w")
        self.dtc_table.column("status", width=100, anchor="w")
        self.dtc_table.column("description", width=500, anchor="w")
        self.dtc_table.pack(fill="x", padx=5, pady=(0, 5))

        self.body_frame = ctk.CTkFrame(self)
        self.body_frame.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        output_frame = ctk.CTkFrame(self.body_frame)
        output_frame.pack(side="left", fill="both", expand=True, padx=(0, 5))
        ctk.CTkLabel(output_frame, text="Resultados").pack(anchor="w")
        self.output_box = ctk.CTkTextbox(output_frame, state="disabled")
        self.output_box.pack(fill="both", expand=True)

        self.traffic_frame = ctk.CTkFrame(self.body_frame)
        ctk.CTkLabel(self.traffic_frame, text="Trafego (sniffer)").pack(anchor="w")
        self.traffic_box = ctk.CTkTextbox(self.traffic_frame, state="disabled")
        self.traffic_box.pack(fill="both", expand=True)
        self.traffic_frame.pack(side="left", fill="both", expand=True, padx=(5, 0))

    def _setup_dtc_table_style(self) -> None:
        # ttk.Treeview nao segue o tema escuro do customtkinter por padrao. Os
        # valores abaixo (fundo #1D1E1E, texto #DCE4EE, fonte Roboto 13, azul
        # #1F6AA5) sao os MESMOS valores exatos do tema "blue" dark do
        # customtkinter (CTkTextbox.fg_color/text_color e CTkButton.fg_color),
        # para a tabela nao destoar visualmente dos outros paineis da janela.
        style = ttk.Style()
        style.theme_use("default")
        table_font = ("Roboto", 13)
        style.configure(
            "Astra.Treeview",
            background="#1D1E1E",
            fieldbackground="#1D1E1E",
            foreground="#DCE4EE",
            borderwidth=0,
            rowheight=26,
            font=table_font,
        )
        style.configure(
            "Astra.Treeview.Heading",
            background="#1F6AA5",
            foreground="#DCE4EE",
            font=table_font,
        )
        style.map("Astra.Treeview", background=[("selected", "#1F6AA5")])

    def _on_vehicle_changed(self, _selected_vehicle: str | None = None) -> None:
        profile = get_profile(self.vehicle_var.get())
        modules = list(profile.module_addresses.keys())
        self.module_menu.configure(values=modules)
        self.module_var.set(modules[0])

    def _on_toggle_traffic(self) -> None:
        if self.show_traffic_var.get():
            self.traffic_frame.pack(side="left", fill="both", expand=True, padx=(5, 0))
        else:
            self.traffic_frame.pack_forget()

    # ---- filas / thread principal ----

    def _poll_queues(self) -> None:
        while not self._traffic_queue.empty():
            self._append_text(self.traffic_box, self._traffic_queue.get_nowait())
        while not self._output_queue.empty():
            self._append_text(self.output_box, self._output_queue.get_nowait())
        while not self._dtc_queue.empty():
            self._populate_dtc_table(self._dtc_queue.get_nowait())
        self._maybe_send_keepalive()
        self._poll_job = self.after(100, self._poll_queues)

    def _maybe_send_keepalive(self) -> None:
        if self._transport is None or self._keepalive_in_flight:
            return
        if time.monotonic() - self._last_activity_at < KEEPALIVE_IDLE_SECONDS:
            return
        self._keepalive_in_flight = True
        self._run_in_background(self._keepalive_worker)

    def _keepalive_worker(self) -> None:
        try:
            protocol.send_tester_present(self._transport, self._codec)
        except Exception:
            pass  # falha silenciosa -- nao poluir o log so por causa do keepalive
        finally:
            self._keepalive_in_flight = False

    def _populate_dtc_table(self, dtcs: list) -> None:
        for row in self.dtc_table.get_children():
            self.dtc_table.delete(row)
        for dtc in dtcs:
            self.dtc_table.insert("", "end", values=(dtc.code, f"0x{dtc.status:02X}", describe_dtc(dtc.code)))

    def _append_text(self, box: ctk.CTkTextbox, line: str) -> None:
        box.configure(state="normal")
        box.insert("end", line + "\n")
        box.see("end")
        box.configure(state="disabled")

    def _on_transport_log(self, direction: str, data: bytes) -> None:
        self._traffic_queue.put(f"{direction} -> {data.hex(' ').upper()}")
        self._last_activity_at = time.monotonic()

    # ---- conexao ----

    def _on_connect_clicked(self) -> None:
        if self._transport is not None:
            self._disconnect()
            return
        threading.Thread(target=self._connect_worker, daemon=True).start()

    def _connect_worker(self) -> None:
        profile = get_profile(self.vehicle_var.get())
        module = self.module_var.get()
        target_address = profile.module_addresses[module]

        if self.sim_var.get():
            codec = KWP2000Frame(target_address=target_address)
            ecu = SimulatedECU(codec=codec, kb1=0x6B, kb2=0x8F, target_address=target_address)
            inner_transport = SimulatedTransport(ecu)
        else:
            port = self.port_entry.get() or "COM3"
            inner_transport = RealSerialTransport(port=port)

        transport = LoggingTransport(inner_transport, self._on_transport_log)
        transport.open()

        init_method = self.init_var.get()
        try:
            if init_method == "fast":
                codec, info = protocol.fast_init(transport, target_address=target_address)
            else:
                info = protocol.slow_5baud_init(transport, target_address=target_address)
                codec = protocol.make_codec(info, target_address=target_address)
            if info.kind is protocol.ProtocolKind.KWP2000:
                protocol.start_diagnostic_session(transport, codec)
        except Exception as err:
            self._output_queue.put(f"[-] Falha ao conectar: {err}")
            transport.close()
            return

        self._transport = transport
        self._codec = codec
        self._output_queue.put(
            f"[+] Conectado ao modulo '{module}' (init={init_method}): protocolo {info.kind.value}"
        )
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
            self._dtc_queue.put(dtcs)
            if dtcs:
                self._output_queue.put(f"[+] {len(dtcs)} DTC(s) encontrado(s) -- ver tabela acima.")
            else:
                self._output_queue.put("[+] Nenhum DTC encontrado.")
        except Exception as err:
            self._output_queue.put(f"[-] Erro ao ler DTCs: {err}")

    def _on_clear_dtcs_clicked(self) -> None:
        self._run_in_background(self._clear_dtcs_worker)

    def _clear_dtcs_worker(self) -> None:
        try:
            services.clear_dtcs(self._transport, self._codec)
            self._dtc_queue.put([])
            self._output_queue.put("[+] DTCs limpos com sucesso.")
        except Exception as err:
            self._output_queue.put(f"[-] Erro ao limpar DTCs: {err}")

    def _on_pair_clicked(self) -> None:
        self._run_in_background(self._pair_worker)

    def _pair_worker(self) -> None:
        profile = get_profile(self.vehicle_var.get())
        algorithm = available_algorithms()[profile.default_security_algorithm]
        try:
            seed = security_access.request_seed(self._transport, self._codec)
            self._output_queue.put(f"[+] Seed recebido: {seed.hex(' ').upper()}")
            key = algorithm.compute_key(seed)
            self._output_queue.put(
                f"[+] Key calculada (algoritmo '{profile.default_security_algorithm}'): {key.hex(' ').upper()}"
            )
            security_access.send_key(self._transport, self._codec, 0x02, key)
            self._output_queue.put("[+] Security Access concluido.")
            remote_pairing.learn_new_key(self._transport, self._codec)
            self._output_queue.put("[+] Pareamento concluido.")
        except Exception as err:
            self._output_queue.put(f"[-] Erro no pareamento: {err}")

    # ---- escanear todos os modulos ----

    def _on_scan_all_clicked(self) -> None:
        self._run_in_background(self._scan_all_worker)

    def _build_scan_transport(self, target_address: int):
        if self.sim_var.get():
            codec = KWP2000Frame(target_address=target_address)
            ecu = SimulatedECU(codec=codec, kb1=0x6B, kb2=0x8F, target_address=target_address)
            inner_transport = SimulatedTransport(ecu)
        else:
            port = self.port_entry.get() or "COM3"
            inner_transport = RealSerialTransport(port=port)
        return LoggingTransport(inner_transport, self._on_transport_log)

    def _scan_all_worker(self) -> None:
        profile = get_profile(self.vehicle_var.get())
        init_method = self.init_var.get()
        self._output_queue.put(
            f"[*] Escaneando todos os modulos de '{profile.display_name}' (init={init_method})..."
        )
        for result in scan_modules(self._build_scan_transport, profile.module_addresses, init_method=init_method):
            if result.success:
                self._output_queue.put(
                    f"[+] {result.module}: {result.protocol_kind}, "
                    f"ECU ID='{result.ecu_id}', {result.dtc_count} DTC(s)"
                )
            else:
                self._output_queue.put(f"[-] {result.module}: falhou -- {result.error}")

    # ---- referencia ----

    def _on_reference_clicked(self):
        return open_reference_window(self)
