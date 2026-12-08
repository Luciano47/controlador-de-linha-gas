"""
Simulador de Operação - Sistema de Gás GLP
Requer apenas Python 3 (tkinter nativo)
"""

import tkinter as tk
from tkinter import messagebox
import random


# ============================================================
#  MODELOS DE DOMÍNIO
# ============================================================

class Tanque:
    def __init__(self, nome, capacidade_m3, temp_inicial=25.0, vol_inicial=0.0):
        self.nome = nome
        self.capacidade = capacidade_m3
        self.volume = vol_inicial          # m³ de líquido
        self.temperatura = temp_inicial    # °C
        self.pressao = 5.0                 # bar
        self.valvula_entrada = False
        self.valvula_saida = False
        self.valvula_seguranca = False
        self.volume_anterior = vol_inicial
        self.nivel_max_alarme = capacidade_m3 * 0.92  # 92% => alarme
        self.alarme_volume = vol_inicial >= self.nivel_max_alarme
        self._alarme_emitido = False

    @property
    def nivel_pct(self):
        return (self.volume / self.capacidade) * 100 if self.capacidade else 0

    def atualizar(self, dt, fluxo_entrada, fluxo_saida, temp_ambiente):
        # Balanço de massa
        self.volume_anterior = self.volume
        delta = (fluxo_entrada - fluxo_saida) * dt
        self.volume = max(0.0, min(self.capacidade, self.volume + delta))

        # Troca térmica simplificada com ambiente + efeito de transferência
        dif = temp_ambiente - self.temperatura
        self.temperatura += dif * 0.01 * dt
        # GLP em movimento esquenta levemente
        self.temperatura += (fluxo_entrada + fluxo_saida) * 0.001 * dt
        self.temperatura = max(-10.0, min(80.0, self.temperatura))

        # Pressão aumenta com temperatura (simplificado)
        self.pressao = 2.0 + self.temperatura * 0.15 + self.nivel_pct * 0.02

        # Alarme ativo enquanto o volume estiver no limite ou acima dele
        self.alarme_volume = self.volume >= self.nivel_max_alarme


class Central:
    """Central de controle de carga/descarga no porto."""
    def __init__(self):
        self.porto_aberto = False
        self.controle_automatico = True
        self.tempo_operacao_min = 0   # minutos restantes p/ operação segura
        self.janela_segura = True
        self.modo = "AUTO"  # AUTO / MANUAL

    def avaliar_janela(self, vento_kmh, visibilidade_km):
        # Critérios operacionais simplificados
        ok = (vento_kmh < 40) and (visibilidade_km > 1.0)
        self.janela_segura = ok
        return ok


# ============================================================
#  SIMULADOR / INTERFACE
# ============================================================

class SimuladorGLP:
    def __init__(self, root):
        self.root = root
        self.root.title("Simulador Operacional - Terminal GLP")
        self.root.geometry("1280x820")
        self.root.configure(bg="#101820")

        self.rodando = True
        self.tempo_total = 0  # segundos simulados
        self.tick = 0

        # Ambiente
        self.temp_ambiente = 28.0
        self.vento = 12.0
        self.visibilidade = 8.0

        # Tanques
        self.tanques = [
            Tanque("TQ-01", 1000, 26.0, 400),
            Tanque("TQ-02", 1000, 25.0, 650),
            Tanque("TQ-03", 800, 27.0, 200),
            Tanque("TQ-04", 800, 24.0, 500),
        ]

        # Central e porto
        self.central = Central()

        # Caminhões
        self.caminhoes = [
            {"id": "CAM-01", "status": "Aguardando", "tanque": "TQ-01", "fluxo": 0.0},
            {"id": "CAM-02", "status": "Aguardando", "tanque": "TQ-02", "fluxo": 0.0},
        ]
        # Navios / balsas
        self.navios = [
            {"id": "NAV-ALPHA", "tipo": "Navio",  "status": "Aguardando", "tanque": "TQ-03", "fluxo": 0.0},
            {"id": "BAL-01",    "tipo": "Balsa",  "status": "Aguardando", "tanque": "TQ-04", "fluxo": 0.0},
        ]

        # Válvula de segurança geral (emergência)
        self.emergencia_ativa = False
        self.fluxo_liquido = 0.0
        self.fluxo_gas = 0.0

        self._construir_ui()
        self.root.protocol("WM_DELETE_WINDOW", self._fechar)
        self._loop()

    def _fechar(self):
        self.rodando = False
        self.root.destroy()

    # ---------------- UI ----------------
    def _construir_ui(self):
        header = tk.Frame(self.root, bg="#0a3d62", height=50)
        header.pack(fill="x")
        tk.Label(header, text="🛢  TERMINAL GLP — SIMULADOR OPERACIONAL",
                 bg="#0a3d62", fg="white", font=("Consolas", 16, "bold")).pack(pady=8)

        # Corpo principal: esquerda (tanques) / direita (porto)
        corpo = tk.Frame(self.root, bg="#101820")
        corpo.pack(fill="both", expand=True, padx=8, pady=8)

        esquerda = tk.Frame(corpo, bg="#101820")
        esquerda.pack(side="left", fill="both", expand=True)

        direita = tk.Frame(corpo, bg="#101820", width=380)
        direita.pack(side="right", fill="y", padx=(8, 0))

        # ---- Painel de tanques ----
        tk.Label(esquerda, text="TANQUES DE ARMAZENAMENTO",
                 bg="#101820", fg="#00d8ff", font=("Consolas", 13, "bold")).pack(anchor="w")

        self.frame_tanques = tk.Frame(esquerda, bg="#101820")
        self.frame_tanques.pack(fill="both", expand=True, pady=6)

        self.tanque_widgets = []
        for i, tq in enumerate(self.tanques):
            self.tanque_widgets.append(self._criar_widget_tanque(self.frame_tanques, tq, i))

        # ---- Painel de porto ----
        self._criar_painel_porto(direita)

        # ---- Rodapé: ambiente + emergência ----
        self._criar_rodape()

    def _criar_widget_tanque(self, parent, tq, idx):
        f = tk.LabelFrame(parent, text=f" {tq.nome} ", bg="#1b2631",
                          fg="#ffd166", font=("Consolas", 11, "bold"),
                          labelanchor="nw", padx=6, pady=6)
        r, c = divmod(idx, 2)
        f.grid(row=r, column=c, padx=6, pady=6, sticky="nsew")
        parent.grid_columnconfigure(c, weight=1)
        parent.grid_rowconfigure(r, weight=1)

        # Barra de nível
        canvas = tk.Canvas(f, width=180, height=140, bg="#0d1117", highlightthickness=1,
                           highlightbackground="#333")
        canvas.pack()
        # moldura do tanque (desenhada a cada update) - guardamos referência
        tq._canvas = canvas

        lbl_info = tk.Label(f, text="", bg="#1b2631", fg="#e0e0e0",
                            font=("Consolas", 9), justify="left")
        lbl_info.pack(anchor="w", pady=2)
        tq._lbl_info = lbl_info

        # Válvulas
        vf = tk.Frame(f, bg="#1b2631")
        vf.pack(fill="x")
        b_in = tk.Button(vf, text="ENTRADA", width=9, bg="#2e7d32", fg="white",
                         command=lambda t=tq: self._toggle(t, "valvula_entrada"))
        b_in.pack(side="left", padx=2)
        b_out = tk.Button(vf, text="SAÍDA", width=9, bg="#c62828", fg="white",
                          command=lambda t=tq: self._toggle(t, "valvula_saida"))
        b_out.pack(side="left", padx=2)
        b_seg = tk.Button(vf, text="SEGUR.", width=9, bg="#6a1b9a", fg="white",
                          command=lambda t=tq: self._toggle(t, "valvula_seguranca"))
        b_seg.pack(side="left", padx=2)
        tq._b_in, tq._b_out, tq._b_seg = b_in, b_out, b_seg
        return f

    def _criar_painel_porto(self, parent):
        box = tk.LabelFrame(parent, text=" PORTO / CENTRAL ", bg="#1b2631",
                            fg="#00d8ff", font=("Consolas", 11, "bold"),
                            padx=8, pady=8)
        box.pack(fill="x")

        # Status central
        self.lbl_central = tk.Label(box, text="Central: AUTO", bg="#1b2631",
                                     fg="#fff", font=("Consolas", 9), justify="left")
        self.lbl_central.pack(anchor="w")
        self.lbl_porto = tk.Label(box, text="Porto: FECHADO", bg="#1b2631",
                                   fg="#f44336", font=("Consolas", 10, "bold"))
        self.lbl_porto.pack(anchor="w")
        self.lbl_janela = tk.Label(box, text="Janela operacional: —", bg="#1b2631",
                                    fg="#fff", font=("Consolas", 9))
        self.lbl_janela.pack(anchor="w")

        # Controle do porto
        cf = tk.Frame(box, bg="#1b2631")
        cf.pack(fill="x", pady=4)
        self.btn_porto = tk.Button(cf, text="ABRIR PORTO", width=14,
                                    bg="#2e7d32", fg="white",
                                    command=self._toggle_porto)
        self.btn_porto.pack(side="left", padx=2)
        self.btn_auto = tk.Button(cf, text="MODO: AUTO", width=12,
                                   bg="#0277bd", fg="white",
                                   command=self._toggle_modo)
        self.btn_auto.pack(side="left", padx=2)

        # Caminhões
        tk.Label(box, text="CAMINHÕES", bg="#1b2631", fg="#ffd166",
                 font=("Consolas", 10, "bold")).pack(anchor="w", pady=(8, 2))
        self.cam_labels = []
        for cam in self.caminhoes:
            row = tk.Frame(box, bg="#1b2631")
            row.pack(fill="x")
            lbl = tk.Label(row, text="", bg="#1b2631", fg="#ddd",
                           font=("Consolas", 9), width=26, anchor="w")
            lbl.pack(side="left")
            b = tk.Button(row, text="C/D", width=5, bg="#455a64", fg="white",
                          command=lambda c=cam: self._toggle_carga(c))
            b.pack(side="right")
            cam["_lbl"] = lbl
            self.cam_labels.append(lbl)

        # Navios
        tk.Label(box, text="NAVIOS / BALSAS", bg="#1b2631", fg="#ffd166",
                 font=("Consolas", 10, "bold")).pack(anchor="w", pady=(8, 2))
        for nav in self.navios:
            row = tk.Frame(box, bg="#1b2631")
            row.pack(fill="x")
            lbl = tk.Label(row, text="", bg="#1b2631", fg="#ddd",
                           font=("Consolas", 9), width=26, anchor="w")
            lbl.pack(side="left")
            b = tk.Button(row, text="C/D", width=5, bg="#455a64", fg="white",
                          command=lambda n=nav: self._toggle_carga(n))
            b.pack(side="right")
            nav["_lbl"] = lbl

        # Fluxos
        ff = tk.LabelFrame(parent, text=" FLUXOS INSTANTÂNEOS ", bg="#1b2631",
                           fg="#00d8ff", font=("Consolas", 10, "bold"), padx=8, pady=6)
        ff.pack(fill="x", pady=8)
        self.lbl_fluxo_liq = tk.Label(ff, text="Entrada: 0.0 m³/h", bg="#1b2631",
                                       fg="#00e676", font=("Consolas", 10))
        self.lbl_fluxo_liq.pack(anchor="w")
        self.lbl_fluxo_gas = tk.Label(ff, text="Saída:   0.0 m³/h", bg="#1b2631",
                                       fg="#ffab00", font=("Consolas", 10))
        self.lbl_fluxo_gas.pack(anchor="w")

    def _criar_rodape(self):
        rod = tk.Frame(self.root, bg="#0a3d62")
        rod.pack(fill="x", side="bottom")

        self.lbl_ambiente = tk.Label(rod, text="", bg="#0a3d62", fg="white",
                                      font=("Consolas", 10))
        self.lbl_ambiente.pack(side="left", padx=10, pady=6)

        self.lbl_tempo = tk.Label(rod, text="", bg="#0a3d62", fg="#ffd166",
                                   font=("Consolas", 10, "bold"))
        self.lbl_tempo.pack(side="left", padx=20)

        self.btn_emerg = tk.Button(rod, text="🛑 PARADA DE EMERGÊNCIA",
                                    bg="#d32f2f", fg="white",
                                    font=("Consolas", 10, "bold"),
                                    command=self._emergencia)
        self.btn_emerg.pack(side="right", padx=10, pady=4)

    # ---------------- Ações ----------------
    def _toggle(self, tq, attr):
        if self.emergencia_ativa and attr != "valvula_seguranca":
            messagebox.showwarning("Emergência", "Sistema em parada de emergência!")
            return
        setattr(tq, attr, not getattr(tq, attr))

    def _toggle_porto(self):
        if self.central.modo == "AUTO":
            messagebox.showinfo("Porto", "Modo AUTO ativo — controle automático pela central.")
            return
        if not self.central.janela_segura and not self.central.porto_aberto:
            messagebox.showwarning("Segurança", "Condições ambientais desfavoráveis!")
            return
        self.central.porto_aberto = not self.central.porto_aberto

    def _toggle_modo(self):
        self.central.modo = "MANUAL" if self.central.modo == "AUTO" else "AUTO"

    def _toggle_carga(self, entidade):
        if self.emergencia_ativa:
            messagebox.showwarning("Emergência", "Operação bloqueada.")
            return
        if not self.central.porto_aberto:
            messagebox.showwarning("Porto", "Porto fechado. Operação não permitida.")
            return
        if entidade["status"] in ("Aguardando", "Parado"):
            entidade["status"] = "Carregando"
        elif entidade["status"] == "Carregando":
            entidade["status"] = "Descarregando"
        else:
            entidade["status"] = "Parado"
            entidade["fluxo"] = 0.0

    def _emergencia(self):
        self.emergencia_ativa = not self.emergencia_ativa
        if self.emergencia_ativa:
            for tq in self.tanques:
                tq.valvula_entrada = False
                tq.valvula_saida = False
                tq.valvula_seguranca = True
            self.central.porto_aberto = False
            for e in self.caminhoes + self.navios:
                e["status"] = "Parado"
                e["fluxo"] = 0.0
            self.btn_emerg.config(text="✅ REARMAR SISTEMA", bg="#2e7d32")
            messagebox.showinfo("Emergência", "Parada de emergência ativada!\nTodas as válvulas fechadas.")
        else:
            self.btn_emerg.config(text="🛑 PARADA DE EMERGÊNCIA", bg="#d32f2f")
            for tq in self.tanques:
                tq.valvula_seguranca = False
            messagebox.showinfo("Sistema", "Sistema rearmado.")

    # ---------------- Loop de simulação ----------------
    def _loop(self):
        if not self.rodando:
            return

        dt = 1.0  # 1s real = 1s simulado
        self.tempo_total += dt
        self.tick += 1

        # Variação ambiental
        if self.tick % 10 == 0:
            self.temp_ambiente += random.uniform(-0.4, 0.4)
            self.temp_ambiente = max(10, min(45, self.temp_ambiente))
            self.vento += random.uniform(-2, 2)
            self.vento = max(0, min(80, self.vento))
            self.visibilidade += random.uniform(-0.5, 0.5)
            self.visibilidade = max(0.1, min(15, self.visibilidade))
            self.central.avaliar_janela(self.vento, self.visibilidade)

        # Controle automático do porto
        if self.central.modo == "AUTO" and not self.emergencia_ativa:
            self.central.porto_aberto = self.central.janela_segura

        # Janela operacional restante (simulada em minutos)
        if self.central.janela_segura:
            self.central.tempo_operacao_min = max(0, 60 - int(self.tempo_total / 60) % 60)
        else:
            self.central.tempo_operacao_min = 0

        # Fluxo de entidades -> tanques
        # "Carregando" = carregar o caminhão/navio: o GLP SAI do tanque.
        # "Descarregando" = descarregar o caminhão/navio: o GLP ENTRA no tanque.
        fluxo_por_tanque = {tq.nome: [0.0, 0.0] for tq in self.tanques}  # [entrada, saida]
        tanque_por_nome = {tq.nome: tq for tq in self.tanques}

        for ent in self.caminhoes + self.navios:
            if not self.central.porto_aberto or self.emergencia_ativa:
                ent["fluxo"] = 0.0
                if ent["status"] not in ("Parado", "Aguardando"):
                    ent["status"] = "Aguardando"
                continue

            tq_ent = tanque_por_nome[ent["tanque"]]
            if ent["status"] == "Carregando":
                # Só há fluxo se a válvula de SAÍDA do tanque estiver aberta
                ent["fluxo"] = 45.0 if tq_ent.valvula_saida else 0.0
                fluxo_por_tanque[ent["tanque"]][1] += ent["fluxo"] / 3600.0  # m³/s
            elif ent["status"] == "Descarregando":
                # Só há fluxo se a válvula de ENTRADA do tanque estiver aberta
                ent["fluxo"] = 40.0 if tq_ent.valvula_entrada else 0.0
                fluxo_por_tanque[ent["tanque"]][0] += ent["fluxo"] / 3600.0  # m³/s
            else:
                ent["fluxo"] = 0.0

        # Atualiza tanques
        self.fluxo_liquido = 0.0
        self.fluxo_gas = 0.0
        for tq in self.tanques:
            fi, fo = fluxo_por_tanque[tq.nome]
            # válvulas restringem
            if not tq.valvula_entrada:
                fi = 0.0
            if not tq.valvula_saida:
                fo = 0.0
            tq.atualizar(dt, fi, fo, self.temp_ambiente)

            self.fluxo_liquido += fi * 3600
            self.fluxo_gas += fo * 3600

            # Alarme de volume subiu
            if tq.alarme_volume and not tq._alarme_emitido:
                tq._alarme_emitido = True
                self.root.after(0, lambda t=tq: messagebox.showwarning(
                    "ALARME DE VOLUME",
                    f"{t.nome}: volume atingiu {t.nivel_pct:.1f}% da capacidade!"))
            if not tq.alarme_volume:
                tq._alarme_emitido = False

        self._atualizar_ui()
        self.root.after(1000, self._loop)

    # ---------------- Render ----------------
    def _atualizar_ui(self):
        # Tanques
        for tq in self.tanques:
            c = tq._canvas
            c.delete("all")
            w, h = 180, 140
            # corpo do tanque
            c.create_rectangle(20, 15, w-20, h-15, outline="#555", width=2)
            # nível
            nivel_h = (h-30) * (tq.nivel_pct / 100)
            cor = "#00c853" if tq.nivel_pct < 80 else ("#ffab00" if tq.nivel_pct < 92 else "#d50000")
            c.create_rectangle(22, h-16-nivel_h, w-22, h-16, fill=cor, outline="")
            # marcador 92%
            y92 = h-16 - (h-30)*0.92
            c.create_line(20, y92, w-20, y92, fill="#ff5252", dash=(3, 2))
            c.create_text(w/2, 6, text=f"{tq.nivel_pct:.1f}%",
                          fill="white", font=("Consolas", 9, "bold"))

            tq._lbl_info.config(
                text=(f"Vol: {tq.volume:6.1f}/{tq.capacidade:.0f} m³\n"
                      f"Temp: {tq.temperatura:5.1f} °C\n"
                      f"Press: {tq.pressao:4.2f} bar")
            )
            tq._b_in.config(bg="#2e7d32" if tq.valvula_entrada else "#455a64")
            tq._b_out.config(bg="#c62828" if tq.valvula_saida else "#455a64")
            tq._b_seg.config(bg="#6a1b9a" if tq.valvula_seguranca else "#455a64")

        # Central
        self.lbl_central.config(text=f"Central: {self.central.modo}  |  Emergência: "
                                       f"{'ATIVA' if self.emergencia_ativa else 'normal'}")
        if self.central.porto_aberto:
            self.lbl_porto.config(text="Porto: ABERTO", fg="#00e676")
        else:
            self.lbl_porto.config(text="Porto: FECHADO", fg="#f44336")

        self.lbl_janela.config(
            text=f"Janela operacional: {'OK' if self.central.janela_segura else 'BLOQUEADA'} "
                 f"| Tempo restante: {self.central.tempo_operacao_min} min")

        for ent in self.caminhoes + self.navios:
            ent["_lbl"].config(
                text=f"{ent['id']:<9} {ent['status']:<12} {ent['fluxo']:5.0f} m³/h")

        # Fluxos (entrada = descarregando para o tanque, saída = carregando do tanque)
        self.lbl_fluxo_liq.config(text=f"Entrada: {self.fluxo_liquido:6.1f} m³/h")
        self.lbl_fluxo_gas.config(text=f"Saída:   {self.fluxo_gas:6.1f} m³/h")

        # Ambiente
        seg = "⚠ TEMPERATURA AMBIENTE ALTA" if self.temp_ambiente > 38 else "OK"
        self.lbl_ambiente.config(
            text=f"Ambiente: {self.temp_ambiente:5.1f} °C | Vento: {self.vento:4.1f} km/h | "
                 f"Visib.: {self.visibilidade:4.1f} km | Segurança: {seg}")

        hh = int(self.tempo_total // 3600)
        mm = int((self.tempo_total % 3600) // 60)
        ss = int(self.tempo_total % 60)
        self.lbl_tempo.config(text=f"⏱ {hh:02d}:{mm:02d}:{ss:02d}")


# ============================================================
if __name__ == "__main__":
    root = tk.Tk()
    app = SimuladorGLP(root)
    root.mainloop()