import discord
from discord import app_commands
from discord.ext import commands
import json
import os
import asyncio

# --- CONFIGURAÇÕES ---
TOKEN = "MTQ5ODA1NDEwMDA4NzA3OTAxMw.GpzRza.gHfcIKl4SrMT6nn8Wh_2Kv7MQACAYID7EYGhX4"
CHAVE_PIX = "thiegoprincipal@gmail.com"
DONO_NOME = "Thiego da silva simoes"
CIDADE = "sao paulo"

# --- IDs ---
CARGOS_STAFF = [1497802720285954225, 1497802720323571848, 1497802720374165535]
ID_CANAL_TICKET = 1497802722794274979
ID_CANAL_LOGS = 1497802721292587184
ID_CANAL_BOT_LOG = 1497802721292587182
ID_CANAL_VERIF_LOG = 1497802721292587181
ID_CANAL_VENDAS_LOG = 1497802726078288015
ID_CANAL_PEDIDOS_APROVADOS = 1497802721292587187
ID_CANAL_PRIVADO_VENDAS = 1497802721292587186
ID_CANAL_LOG_CARGOS = 1497802721292587179

# --- PERSISTÊNCIA JSON ---
DB_FILE = "dados.json"

def carregar_dados():
    if os.path.exists(DB_FILE):
        with open(DB_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {
        "titulo": "Nome do seu Produto",
        "descricao": "**Categoria 1**\n• Item A\n\n**Categoria 2**\n• Item B",
        "logo": "https://i.imgur.com/vHqLhWJ.png",
        "cor_embed": 0x2b2d31,
        "planos": [
            {"nome": "Plano ~ 1 Dia", "valor": "10,00", "estoque": "0"},
            {"nome": "Plano ~ 30 Dias", "valor": "50,00", "estoque": "0"}
        ]
    }

def salvar_dados():
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(setup_loja, f, ensure_ascii=False, indent=2)

setup_loja = carregar_dados()


class StarkBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.all()
        super().__init__(command_prefix=["+", "-"], intents=intents)

    async def setup_hook(self):
        guild = discord.Object(id=1497802719841489069)
        self.tree.copy_global_to(guild=guild)
        await self.tree.sync(guild=guild)
        self.add_view(ViewTicketInicial())  # Botão persiste após reinício
        print(f"✅ StarkBot Online!")

    async def on_ready(self):
        canal = self.get_channel(ID_CANAL_BOT_LOG)
        if canal:
            embed = discord.Embed(title="🟢 Bot Online", color=0x2ecc71)
            embed.add_field(name="Bot", value=self.user.mention)
            embed.add_field(name="Servidores", value=str(len(self.guilds)))
            embed.add_field(name="Versão discord.py", value=discord.__version__)
            embed.timestamp = discord.utils.utcnow()
            await canal.send(embed=embed)


bot = StarkBot()


@bot.event
async def on_disconnect():
    canal = bot.get_channel(ID_CANAL_BOT_LOG)
    if canal:
        embed = discord.Embed(title="🔴 Bot Offline / Desconectado", color=0xe74c3c)
        embed.timestamp = discord.utils.utcnow()
        await canal.send(embed=embed)


# --- CRC16 PARA PIX ---
def crc16(data: str) -> str:
    crc = 0xFFFF
    for char in data:
        crc ^= ord(char) << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = (crc << 1) ^ 0x1021
            else:
                crc <<= 1
            crc &= 0xFFFF
    return format(crc, '04X')


def gerar_pix(valor: str, usuario: str) -> str:
    def campo(id_, v):
        return f"{id_}{len(v):02}{v}"

    merchant = campo("00", "br.gov.bcb.pix") + campo("01", CHAVE_PIX)
    nome = DONO_NOME[:25]
    cidade = CIDADE[:15]
    txid = usuario[:25].replace(" ", "")

    payload = (
        campo("00", "01") +
        campo("26", merchant) +
        campo("52", "0000") +
        campo("53", "986") +
        campo("54", valor.replace(",", ".")) +
        campo("58", "BR") +
        campo("59", nome) +
        campo("60", cidade) +
        campo("62", campo("05", txid))
    )
    payload += "6304"
    payload += crc16(payload)
    return payload


# --- 1. PRODUTO PÚBLICO (Design que o cliente vê) ---
class ViewProdutoPublico(discord.ui.View):
    def __init__(self, dados):
        super().__init__(timeout=None)
        self.dados = dados

    @discord.ui.button(label="Ver Opções", style=discord.ButtonStyle.secondary, emoji="🛒", custom_id="ver_opcoes_btn")
    async def ver_opcoes(self, interaction: discord.Interaction, button: discord.ui.Button):
        planos = setup_loja.get("planos", [])
        options = [
            discord.SelectOption(
                label=f"{p['nome']} ~ Disponível",
                description=f"R$ {p['valor']} | Estoque: {p['estoque']}",
                value=str(i)
            )
            for i, p in enumerate(planos)
        ] if planos else [
            discord.SelectOption(
                label=f"{self.dados['nome']} ~ Disponível",
                description=f"R$ {self.dados['preco']} | Estoque: {self.dados['estoque']}",
                value="0"
            )
        ]

        select = discord.ui.Select(placeholder="Clique aqui para ver as opções", options=options)

        async def callback(i: discord.Interaction):
            idx = int(i.data["values"][0])
            planos_lista = setup_loja.get("planos", [self.dados])
            plano = planos_lista[idx] if idx < len(planos_lista) else self.dados
            nome_plano = plano.get("nome", self.dados["nome"])
            valor_plano = plano.get("valor", plano.get("preco", "0,00"))

            guild = i.guild
            user = i.user
            overwrites = {
                guild.default_role: discord.PermissionOverwrite(view_channel=False),
                user: discord.PermissionOverwrite(view_channel=True, send_messages=True),
                guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True)
            }
            channel = await guild.create_text_channel(name=f"🛒-{user.name}", overwrites=overwrites)
            await i.response.send_message(f"🛒 Ticket aberto em {channel.mention}", ephemeral=True)

            pix = gerar_pix(valor_plano, user.name[:20])
            embed = discord.Embed(title="💳 Checkout - Stark Community", color=setup_loja["cor_embed"])
            embed.add_field(name="Produto", value=nome_plano, inline=False)
            embed.add_field(name="Valor", value=f"R$ {valor_plano}", inline=True)
            embed.add_field(name="Pix Copia e Cola", value=f"```\n{pix}\n```", inline=False)
            embed.set_footer(text="Após pagar, envie o comprovante aqui.")
            await channel.send(content=f"{user.mention}", embed=embed)

            log_vendas = i.guild.get_channel(ID_CANAL_VENDAS_LOG)
            if log_vendas:
                embed_log = discord.Embed(title="🛒 Nova Compra Iniciada", color=0x3498db)
                embed_log.add_field(name="Comprador", value=user.mention)
                embed_log.add_field(name="ID", value=user.id)
                embed_log.add_field(name="Produto", value=nome_plano, inline=False)
                embed_log.add_field(name="Valor", value=f"R$ {valor_plano}", inline=True)
                embed_log.add_field(name="Canal", value=channel.mention, inline=True)
                embed_log.set_thumbnail(url=user.display_avatar.url)
                embed_log.timestamp = discord.utils.utcnow()
                await log_vendas.send(embed=embed_log)

        select.callback = callback
        view_menu = discord.ui.View()
        view_menu.add_item(select)
        await interaction.response.send_message(content="", view=view_menu, ephemeral=True)


# --- 2. PAINEL DE CRIAÇÃO ---
class PainelCriador(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.dados = {
            "nome": setup_loja.get("titulo", "Produto Shark"),
            "desc": setup_loja.get("descricao", "**Benefícios**\n• Exemplo 1\n• Exemplo 2"),
            "preco": setup_loja.get("planos", [{"valor": "10,00"}])[0]["valor"] if setup_loja.get("planos") else "10,00",
            "estoque": setup_loja.get("planos", [{"estoque": "0"}])[0]["estoque"] if setup_loja.get("planos") else "0",
            "imagem": setup_loja.get("logo", "https://i.imgur.com/vHqLhWJ.png"),
            "banner": setup_loja.get("banner", "")
        }

    def render_embed(self):
        planos_txt = "\n".join([f"• {p['nome']} — R$ {p['valor']} | Estoque: {p['estoque']}" for p in setup_loja.get("planos", [])])
        embed = discord.Embed(title="⚙️ Configurando Produto", color=setup_loja["cor_embed"])
        embed.description = (
            f"**Nome:** {self.dados['nome']}\n"
            f"**Preço:** R$ {self.dados['preco']}\n"
            f"**Estoque:** {self.dados['estoque']}\n\n"
            f"**Descrição:**\n{self.dados['desc']}"
            + (f"\n\n**Planos:**\n{planos_txt}" if planos_txt else "")
        )
        if self.dados["imagem"]:
            embed.set_thumbnail(url=self.dados["imagem"])
        if self.dados["banner"]:
            embed.set_image(url=self.dados["banner"])
        return embed

    @discord.ui.button(label="Editar Infos", style=discord.ButtonStyle.secondary, emoji="📝")
    async def edit_info(self, interaction: discord.Interaction, btn: discord.ui.Button):
        modal = discord.ui.Modal(title="Configurações Básicas")
        n = discord.ui.TextInput(label="Nome", default=self.dados["nome"])
        p = discord.ui.TextInput(label="Preço", default=self.dados["preco"])
        e = discord.ui.TextInput(label="Estoque", default=self.dados["estoque"])
        modal.add_item(n)
        modal.add_item(p)
        modal.add_item(e)

        async def cb(i: discord.Interaction):
            self.dados.update({"nome": n.value, "preco": p.value, "estoque": e.value})
            setup_loja["titulo"] = n.value
            salvar_dados()
            await i.response.edit_message(embed=self.render_embed())

        modal.on_submit = cb
        await interaction.response.send_modal(modal)

    @discord.ui.button(label="Editar Descrição", style=discord.ButtonStyle.secondary, emoji="📄")
    async def edit_desc(self, interaction: discord.Interaction, btn: discord.ui.Button):
        modal = discord.ui.Modal(title="Editar Descrição")
        d = discord.ui.TextInput(label="Conteúdo", style=discord.TextStyle.paragraph, default=self.dados["desc"])
        modal.add_item(d)

        async def cb(i: discord.Interaction):
            self.dados["desc"] = d.value
            setup_loja["descricao"] = d.value
            salvar_dados()
            await i.response.edit_message(embed=self.render_embed())

        modal.on_submit = cb
        await interaction.response.send_modal(modal)

    @discord.ui.button(label="Alterar Foto/Banner", style=discord.ButtonStyle.secondary, emoji="🖼️")
    async def edit_media(self, interaction: discord.Interaction, btn: discord.ui.Button):
        modal = discord.ui.Modal(title="Mídias do Produto")
        img = discord.ui.TextInput(label="Link da Foto (Thumbnail)", default=self.dados["imagem"])
        ban = discord.ui.TextInput(label="Link do Banner (Imagem Grande)", placeholder="Deixe vazio se não quiser", required=False, default=self.dados["banner"])
        modal.add_item(img)
        modal.add_item(ban)

        async def cb(i: discord.Interaction):
            self.dados.update({"imagem": img.value, "banner": ban.value})
            setup_loja["logo"] = img.value
            setup_loja["banner"] = ban.value
            salvar_dados()
            await i.response.edit_message(embed=self.render_embed())

        modal.on_submit = cb
        await interaction.response.send_modal(modal)

    @discord.ui.button(label="Adicionar Plano", style=discord.ButtonStyle.primary, emoji="➕", row=1)
    async def add_plano(self, interaction: discord.Interaction, btn: discord.ui.Button):
        modal = discord.ui.Modal(title="Novo Plano")
        n = discord.ui.TextInput(label="Nome do Plano", placeholder="Ex: Mod Menu ~ 30 Dias")
        v = discord.ui.TextInput(label="Preço", placeholder="Ex: 50,00")
        e = discord.ui.TextInput(label="Estoque", placeholder="Ex: 100")
        modal.add_item(n)
        modal.add_item(v)
        modal.add_item(e)

        async def cb(i: discord.Interaction):
            setup_loja.setdefault("planos", []).append({"nome": n.value, "valor": v.value, "estoque": e.value})
            salvar_dados()
            await i.response.edit_message(embed=self.render_embed())

        modal.on_submit = cb
        await interaction.response.send_modal(modal)

    @discord.ui.button(label="Limpar Planos", style=discord.ButtonStyle.danger, emoji="🗑️", row=1)
    async def limpar_planos(self, interaction: discord.Interaction, btn: discord.ui.Button):
        setup_loja["planos"] = []
        salvar_dados()
        await interaction.response.edit_message(embed=self.render_embed())

    @discord.ui.button(label="Postar no Catálogo", style=discord.ButtonStyle.success, emoji="🚀", row=2)
    async def publicar(self, interaction: discord.Interaction, btn: discord.ui.Button):
        embed = discord.Embed(
            title=self.dados["nome"],
            description=self.dados["desc"],
            color=setup_loja["cor_embed"]
        )
        if self.dados["imagem"]:
            embed.set_thumbnail(url=self.dados["imagem"])
        if self.dados["banner"]:
            embed.set_image(url=self.dados["banner"])
        content = f"Apartir de **R$ {self.dados['preco']}**\nClique no botão \"Ver Opções\""
        await interaction.channel.send(content=content, embed=embed, view=ViewProdutoPublico(self.dados.copy()))
        await interaction.response.send_message("✅ Produto publicado!", ephemeral=True)


# --- SISTEMA DE VERIFICAÇÃO ---
@bot.tree.command(name="verificacao", description="Configura o sistema de verificação da Stark Community")
@app_commands.checks.has_permissions(administrator=True)
async def verif(interaction: discord.Interaction):
    class VerifButton(discord.ui.View):
        def __init__(self):
            super().__init__(timeout=None)

        @discord.ui.button(label="Concluir Verificação", style=discord.ButtonStyle.green, emoji="✅", custom_id="verif_stark")
        async def confirm(self, interaction: discord.Interaction, btn: discord.ui.Button):
            guild = interaction.guild
            user = interaction.user

            cargo_id_1 = 1497802719841489073
            cargo_id_2 = 1497802719841489074
            role1 = guild.get_role(cargo_id_1)
            role2 = guild.get_role(cargo_id_2)

            try:
                cargos_para_dar = []
                if role1: cargos_para_dar.append(role1)
                if role2: cargos_para_dar.append(role2)

                if cargos_para_dar:
                    await user.add_roles(*cargos_para_dar)
                    await interaction.response.send_message("✅ Verificação concluída! Bem-vindo à **Stark Community**.", ephemeral=True)

                    log_canal = interaction.guild.get_channel(ID_CANAL_VERIF_LOG)
                    if log_canal:
                        embed_log = discord.Embed(title="✅ Membro Verificado", color=0x2ecc71)
                        embed_log.add_field(name="Membro", value=user.mention)
                        embed_log.add_field(name="ID", value=user.id)
                        embed_log.add_field(name="Cargos dados", value=", ".join(r.name for r in cargos_para_dar))
                        embed_log.set_thumbnail(url=user.display_avatar.url)
                        embed_log.timestamp = discord.utils.utcnow()
                        await log_canal.send(embed=embed_log)
                else:
                    await interaction.response.send_message("❌ Erro técnico: Cargos não encontrados. Avise um admin.", ephemeral=True)
            except discord.Forbidden:
                await interaction.response.send_message("❌ Erro de permissão: O cargo do bot precisa estar acima dos cargos de verificação!", ephemeral=True)

    desc = (
        "✅ **Sistema de Verificação**\n\n"
        "Bem-vindo à **Stark Community**.\n"
        "Para garantir a segurança de todos e manter nossa comunidade organizada, "
        "é necessário concluir a verificação antes de acessar o restante do servidor.\n\n"
        "**Após a verificação, você terá acesso completo a:**\n\n"
        "📢 Todos os canais da comunidade\n"
        "💬 Áreas de interação e networking\n"
        "🎉 Eventos, novidades e atualizações exclusivas\n"
        "🛠️ Recursos, suporte e conteúdos especiais\n\n"
        "**Como verificar:**\n"
        "Clique no botão abaixo para confirmar que leu e concorda com as regras do servidor.\n\n"
        "🔐 *Segurança • Organização • Comunidade*\n"
        "**Seja bem-vindo à Stark Community.**"
    )

    embed = discord.Embed(title="🛡️ PORTAL DE ENTRADA", description=desc, color=0x2ecc71)
    embed.set_footer(text="Stark Community • Proteção Anti-Bot")
    await interaction.response.send_message(embed=embed, view=VerifButton())


# --- COMANDOS ---
@bot.tree.command(name="criar_produto", description="Abre o painel de design da loja")
@app_commands.checks.has_permissions(administrator=True)
async def cmd_criar(interaction: discord.Interaction):
    view = PainelCriador()
    await interaction.response.send_message(embed=view.render_embed(), view=view, ephemeral=True)


@bot.tree.command(name="produto", description="Cria um produto com entrega de cargo automática")
@app_commands.describe(
    nome="Nome do produto",
    descricao="Descrição do produto",
    preco1="Preço principal",
    preco2="Preço promocional (opcional)",
    imagem="URL da imagem do produto",
    cargo="Cargo que o comprador receberá"
)
@app_commands.checks.has_permissions(administrator=True)
async def cmd_produto(interaction: discord.Interaction, nome: str, descricao: str, preco1: str, preco2: str, imagem: str, cargo: discord.Role):
    class ProdutoView(discord.ui.View):
        def __init__(self):
            super().__init__(timeout=None)

        @discord.ui.button(label="Comprar Produto", style=discord.ButtonStyle.green, emoji="🛒")
        async def comprar(self, i: discord.Interaction, button: discord.ui.Button):
            role = i.guild.get_role(cargo.id)
            if role:
                await i.user.add_roles(role)
                await i.response.send_message(f"✅ Compra realizada! Você recebeu o cargo {role.mention}.", ephemeral=True)
            else:
                await i.response.send_message("❌ Cargo não encontrado.", ephemeral=True)

    embed = discord.Embed(title=f"🛍️ {nome}", description=descricao, color=discord.Color.blue())
    embed.add_field(name="💰 Preço", value=preco1, inline=True)
    if preco2:
        embed.add_field(name="🔥 Promoção", value=preco2, inline=True)
    embed.add_field(name="🎁 Benefício", value=f"Cargo: {cargo.mention}", inline=False)
    embed.set_image(url=imagem)
    embed.set_footer(text="Clique no botão abaixo para comprar")
    await interaction.response.send_message(embed=embed, view=ProdutoView())


@bot.command(name="lock")
@commands.has_permissions(manage_channels=True)
async def lock_unlock(ctx):
    pode_falar = (ctx.prefix == "-")
    acao = "trancado 🔒" if ctx.prefix == "+" else "destrancado 🔓"
    await ctx.channel.set_permissions(ctx.guild.default_role, send_messages=pode_falar)
    await ctx.send(f"✅ Este canal foi **{acao}**!")


@bot.command(name="limpar", aliases=["clear", "purge"])
@commands.has_permissions(manage_messages=True)
async def limpar(ctx, quantidade: int = 10):
    if quantidade < 1:
        return await ctx.send("❌ Informe um número maior que 0.", delete_after=5)
    if quantidade > 100:
        return await ctx.send("❌ Máximo de 100 mensagens por vez.", delete_after=5)
    apagadas = await ctx.channel.purge(limit=quantidade + 1)
    confirmacao = await ctx.send(f"🧹 | {len(apagadas) - 1} mensagens apagadas com sucesso.")
    await asyncio.sleep(5)
    await confirmacao.delete()


# --- SISTEMA DE TICKET ---
class TicketModal(discord.ui.Modal, title="Central de Atendimento"):
    problema = discord.ui.TextInput(
        label="Dúvida ou Suporte",
        style=discord.TextStyle.paragraph,
        placeholder="Descreva detalhadamente o motivo do seu contato para que possamos te ajudar o mais rápido possível...",
        min_length=15,
        max_length=1000
    )

    async def on_submit(self, interaction: discord.Interaction):
        guild = interaction.guild
        user = interaction.user

        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            user: discord.PermissionOverwrite(view_channel=True, send_messages=True, attach_files=True, embed_links=True),
        }

        for role_id in CARGOS_STAFF:
            role = guild.get_role(role_id)
            if role:
                overwrites[role] = discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_messages=True)

        canal = await guild.create_text_channel(
            name=f"🎫-{user.name}",
            overwrites=overwrites,
            category=interaction.channel.category
        )

        embed_sucesso = discord.Embed(
            description="✅ | Seu ticket foi aberto com sucesso! Clique no botão abaixo para acessar.",
            color=0x2ecc71
        )
        embed_sucesso.set_author(name="BR MODS - Sistema de Atendimento", icon_url=user.display_avatar.url)
        view_ir = discord.ui.View()
        view_ir.add_item(discord.ui.Button(label="Ir para o Ticket", url=canal.jump_url, emoji="🎫"))
        await interaction.response.send_message(embed=embed_sucesso, view=view_ir, ephemeral=True)

        embed_staff = discord.Embed(
            description=(
                "🔔 | **Seja Bem vindo(a) ao seu ticket**\n\n"
                "📁 | **Categoria do Ticket:**\nSuporte Geral\n\n"
                "⚠️ | **INFORMAÇÕES IMPORTANTES:**\n\n"
                "📢 | Os **TICKETS** São Totalmente Privados, Apenas Membros Da **STAFF** possuem acesso a este canal.\n\n"
                "⚠️ | Evite **MARCAÇÕES**, aguarde até que um **STAFF** esteja disponível para ajudar.\n\n"
                "👥 | Ticket Assumido Por:\n\n"
                "✅ | Este Canal É Destinado Para O Seu **SUPORTE**, Seja Livre Para Dizer O Que Precisa!\n\n"
                "🦈 Obrigado por escolher nossos serviços. Estamos prontos para ajudar."
            ),
            color=0x2b2d31
        )
        embed_staff.set_author(name="BR MODS - Sistema de Atendimento")

        embed_pergunta = discord.Embed(
            title="Descreva seu problema detalhadamente",
            description=f"```{self.problema.value}```",
            color=0x2b2d31
        )

        await canal.send(content=f"{user.mention} | <@&{CARGOS_STAFF[0]}>", embed=embed_staff, view=ViewControlesTicket(user.id))
        await canal.send(embed=embed_pergunta)


class ViewControlesTicket(discord.ui.View):
    def __init__(self, dono_id: int):
        super().__init__(timeout=None)
        self.dono_id = dono_id

    @discord.ui.button(label="Fechar Ticket", style=discord.ButtonStyle.danger, emoji="✖️", custom_id="close_tkt")
    async def fechar(self, interaction: discord.Interaction, btn: discord.ui.Button):
        await interaction.response.send_message("🔒 Fechando ticket em 5 segundos...", ephemeral=False)

        log_canal = interaction.guild.get_channel(ID_CANAL_LOGS)
        if log_canal:
            dono = interaction.guild.get_member(self.dono_id)
            embed_log = discord.Embed(title="🎫 Ticket Fechado", color=0xe74c3c)
            embed_log.add_field(name="Canal", value=interaction.channel.name)
            embed_log.add_field(name="Dono do Ticket", value=dono.mention if dono else f"ID: {self.dono_id}")
            embed_log.add_field(name="Fechado por", value=interaction.user.mention)
            embed_log.timestamp = discord.utils.utcnow()
            await log_canal.send(embed=embed_log)

        import asyncio
        await asyncio.sleep(5)
        await interaction.channel.delete()

    @discord.ui.button(label="Assumir Ticket", style=discord.ButtonStyle.success, emoji="✅", custom_id="claim_tkt")
    async def assumir(self, interaction: discord.Interaction, btn: discord.ui.Button):
        await interaction.response.send_message(f"✅ Ticket assumido por {interaction.user.mention}!")

    @discord.ui.button(label="Painel Membro", style=discord.ButtonStyle.secondary, emoji="👤")
    async def painel_membro(self, interaction: discord.Interaction, btn: discord.ui.Button):
        dono = interaction.guild.get_member(self.dono_id)
        embed = discord.Embed(title="👤 Painel do Membro", color=0x2b2d31)
        if dono:
            embed.add_field(name="Nome", value=dono.mention)
            embed.add_field(name="ID", value=dono.id)
            embed.add_field(name="Conta criada em", value=dono.created_at.strftime("%d/%m/%Y"))
            embed.set_thumbnail(url=dono.display_avatar.url)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @discord.ui.button(label="Painel Staff", style=discord.ButtonStyle.secondary, emoji="⚙️")
    async def painel_staff(self, interaction: discord.Interaction, btn: discord.ui.Button):
        is_staff = any(r.id in CARGOS_STAFF for r in interaction.user.roles)
        if not is_staff:
            return await interaction.response.send_message("❌ Apenas Staff pode usar isso.", ephemeral=True)
        embed = discord.Embed(title="⚙️ Painel Staff", color=0x2b2d31)
        embed.add_field(name="Canal", value=interaction.channel.mention)
        embed.add_field(name="Staff", value=interaction.user.mention)
        await interaction.response.send_message(embed=embed, ephemeral=True)


class ViewTicketInicial(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Abrir Ticket", style=discord.ButtonStyle.secondary, emoji="🎫", custom_id="btn_abrir_ticket_clean")
    async def abrir(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(TicketModal())


@bot.tree.command(name="setup_ticket", description="Envia o painel de suporte")
@app_commands.checks.has_permissions(administrator=True)
async def setup_ticket(interaction: discord.Interaction):
    if interaction.channel.id != ID_CANAL_TICKET:
        return await interaction.response.send_message(f"❌ Use este comando no canal <#{ID_CANAL_TICKET}>", ephemeral=True)

    embed = discord.Embed(
        title="Central De Atendimento Ao Cliente.",
        description="• Dúvidas\n• Suporte Ao Cliente\n\n**Sem horário definido, ajudaremos sempre que estivermos disponíveis.**",
        color=0x2b2d31
    )
    embed.set_thumbnail(url="https://i.imgur.com/vHqLhWJ.png")
    await interaction.response.send_message(embed=embed, view=ViewTicketInicial())


bot.run(TOKEN)
