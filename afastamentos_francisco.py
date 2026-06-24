import time
import os
import shutil
import re
from datetime import datetime

import gspread

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC


# =========================
# CONFIGURAÇÕES
# =========================

URL_LOGIN = "https://app.draservsul.com.br/auth/login"
URL_COLABORADOR = "https://app.draservsul.com.br/operacional/colaborador/listar"

USER = input("Usuário: ")
PASSWORD = input("Senha: ")

LINK_PLANILHA = "https://docs.google.com/spreadsheets/d/1_LJ8wKa6zJKe9uSFAhbHFVTJDIwNHyagRb0rhj8aGE0/edit?usp=sharing"
ARQUIVO_JSON = "atestados-fb-.json"
ABA = "JUNHO2026"

INFORMADO_POR = "Matheus"
CONFIRMACAO_MANUAL = True

PASTA_ATESTADOS = r"C:\Users\Oem\Desktop\ATESTADOS ADICIONADOS NO APP\FRANCISCO BELTRAO"
PASTA_PROCESSADOS = r"C:\Users\Oem\Desktop\ATESTADOS ADICIONADOS NO APP\FRANCISCO BELTRAO\OK ADD NO APP"
PASTA_BACKUP = r"S:\RH\ATESTADOS"

COL_STATUS = 1
COL_COD = 3
COL_NOME = 4
COL_DATA = 5
COL_DIAS = 6
COL_CID = 7
COL_OBS = 8
COL_MOTIVO = 9


# =========================
# GOOGLE SHEETS
# =========================

gc = gspread.service_account(filename=ARQUIVO_JSON)
planilha = gc.open_by_url(LINK_PLANILHA)
aba = planilha.worksheet(ABA)
dados = aba.get_all_values()


# =========================
# SELENIUM
# =========================

driver = webdriver.Chrome()
driver.maximize_window()
wait = WebDriverWait(driver, 30)


def texto(valor):
    if valor is None:
        return ""
    return str(valor).strip()


def data_para_arquivo(data):
    data = texto(data)

    if "/" in data:
        return datetime.strptime(data, "%d/%m/%Y").strftime("%d%m%Y")

    return data.replace("/", "").replace("-", "").strip()


def mover_arquivo_atestado(matricula, data_afastamento):
    matricula = texto(matricula)
    data_formatada = data_para_arquivo(data_afastamento)

    os.makedirs(PASTA_BACKUP, exist_ok=True)
    os.makedirs(PASTA_PROCESSADOS, exist_ok=True)

    encontrados = []

    for arquivo in os.listdir(PASTA_ATESTADOS):
        caminho = os.path.join(PASTA_ATESTADOS, arquivo)

        if os.path.isdir(caminho):
            continue

        nome_sem_ext, ext = os.path.splitext(arquivo)

        nome_normalizado = nome_sem_ext.upper().strip()
        nome_normalizado = re.sub(r"\s+", " ", nome_normalizado)
        nome_normalizado = re.sub(r"\s*-\s*", "-", nome_normalizado)

        if (
            nome_normalizado.startswith(matricula)
            and nome_normalizado.endswith(data_formatada)
        ):
            encontrados.append(arquivo)

    if len(encontrados) == 0:
        print(f"⚠️ Arquivo não encontrado: {matricula} / {data_formatada}")
        return False

    if len(encontrados) > 1:
        print("⚠️ Mais de um arquivo encontrado. Não movido:")
        for arq in encontrados:
            print(" -", arq)
        return False

    arquivo = encontrados[0]

    origem = os.path.join(PASTA_ATESTADOS, arquivo)
    destino_backup = os.path.join(PASTA_BACKUP, arquivo)
    destino_processado = os.path.join(PASTA_PROCESSADOS, arquivo)

    if os.path.exists(destino_backup):
        nome_sem_ext, ext = os.path.splitext(arquivo)
        destino_backup = os.path.join(PASTA_BACKUP, f"{nome_sem_ext}_DUPLICADO{ext}")

    if os.path.exists(destino_processado):
        nome_sem_ext, ext = os.path.splitext(arquivo)
        destino_processado = os.path.join(PASTA_PROCESSADOS, f"{nome_sem_ext}_DUPLICADO{ext}")

    shutil.copy2(origem, destino_backup)
    print(f"📄 Copiado para: {destino_backup}")

    shutil.move(origem, destino_processado)
    print(f"📁 Movido para: {destino_processado}")

    return True

def preencher_por_label(label, valor):
    valor = texto(valor)

    if valor == "":
        return

    campo = wait.until(
        EC.element_to_be_clickable(
            (
                By.XPATH,
                f"//label[contains(normalize-space(),'{label}')]/following::input[1] | "
                f"//label[contains(normalize-space(),'{label}')]/following::textarea[1]"
            )
        )
    )

    driver.execute_script("arguments[0].scrollIntoView({block:'center'});", campo)
    time.sleep(0.4)

    campo.click()
    time.sleep(0.2)

    campo.send_keys(Keys.CONTROL + "a")
    campo.send_keys(Keys.DELETE)
    time.sleep(0.2)

    campo.send_keys(valor)
    time.sleep(0.3)

    # FECHA QUALQUER BALÃO/SUGESTÃO DO CAMPO
    campo.send_keys(Keys.ESCAPE)
    time.sleep(0.2)
    campo.send_keys(Keys.TAB)
    time.sleep(0.5)

    print(f"✅ {label}: {valor}")



def pesquisar_e_abrir_afastamento(matricula, nome):
    driver.get(URL_COLABORADOR)

    search = wait.until(
        EC.element_to_be_clickable(
            (By.XPATH, "//input[contains(@placeholder,'Buscar')]")
        )
    )

    search.click()
    search.send_keys(Keys.CONTROL + "a")
    search.send_keys(Keys.DELETE)

    if len(matricula) <= 3:
        termo_busca = nome
        print(f"🔎 Pesquisando por NOME: {nome}")
    else:
        termo_busca = matricula
        print(f"🔎 Pesquisando por MATRÍCULA: {matricula}")

    search.send_keys(termo_busca)
    search.send_keys(Keys.ENTER)

    driver.execute_script("""
        arguments[0].dispatchEvent(new Event('input', { bubbles: true }));
        arguments[0].dispatchEvent(new Event('change', { bubbles: true }));
    """, search)

    time.sleep(4)

    if len(matricula) <= 3:
        nome_maiusculo = nome.upper()

        linhas = driver.find_elements(
            By.XPATH,
            f"//table//tr[.//*[contains(translate(normalize-space(.),'abcdefghijklmnopqrstuvwxyz','ABCDEFGHIJKLMNOPQRSTUVWXYZ'),'{nome_maiusculo}')]]"
        )
    else:
        linhas = driver.find_elements(
            By.XPATH,
            f"//table//tr[.//*[contains(text(),'{matricula}-') or contains(text(),'{matricula} -')]]"
        )

    if not linhas:
        return False

    linha = linhas[0]

    menu = linha.find_element(By.XPATH, ".//td[6]//button")

    driver.execute_script(
        "arguments[0].scrollIntoView({block:'center'});",
        menu
    )

    time.sleep(0.5)

    driver.execute_script(
        "arguments[0].click();",
        menu
    )

    afastamento = wait.until(
        EC.element_to_be_clickable(
            (By.XPATH, "//li[normalize-space()='Afastamento']")
        )
    )

    driver.execute_script("arguments[0].click();", afastamento)

    wait.until(
        EC.visibility_of_element_located(
            (By.XPATH, "//h2[contains(.,'Afastamento do Colaborador')]")
        )
    )

    time.sleep(1)
    return True


def confirmar_afastamento():
    confirmar = wait.until(
        EC.element_to_be_clickable(
            (By.XPATH, "//button[contains(.,'Confirmar')]")
        )
    )

    driver.execute_script("arguments[0].click();", confirmar)

    wait.until(
        EC.invisibility_of_element_located(
            (By.XPATH, "//h2[contains(.,'Afastamento do Colaborador')]")
        )
    )

    wait.until(
        EC.visibility_of_element_located(
            (By.XPATH, "//*[contains(text(),'Afastamento foi lançado')]")
        )
    )


# =========================
# LOGIN
# =========================

driver.get(URL_LOGIN)

wait.until(
    EC.visibility_of_element_located((By.XPATH, "//input[@type='text']"))
).send_keys(USER)

wait.until(
    EC.visibility_of_element_located((By.XPATH, "//input[@type='password']"))
).send_keys(PASSWORD + Keys.ENTER)

time.sleep(5)


# =========================
# LOOP PRINCIPAL
# =========================

print("🚀 Iniciando FRANCISCO BELTRÃO")

for numero_linha, linha in enumerate(dados[4:], start=5):

    status = texto(linha[COL_STATUS]).upper() if len(linha) > COL_STATUS else ""
    matricula = texto(linha[COL_COD]) if len(linha) > COL_COD else ""

    if matricula == "":
        continue

    if status in ["OK", "*"]:
        continue

    if status != "":
        continue

    nome = texto(linha[COL_NOME])
    data_afastamento = texto(linha[COL_DATA])
    dias = texto(linha[COL_DIAS])
    cid = texto(linha[COL_CID])
    observacao = texto(linha[COL_OBS])
    motivo = texto(linha[COL_MOTIVO])

    print("\n==============================")
    print(f"🔎 Linha {numero_linha}")
    print(f"Matrícula: {matricula}")
    print(f"Nome: {nome}")
    print(f"Data: {data_afastamento}")
    print(f"Dias: {dias}")
    print(f"CID: {cid}")
    print(f"Motivo: {motivo}")
    print(f"Observação: {observacao}")
    print("==============================")

    try:
        ok = pesquisar_e_abrir_afastamento(matricula, nome)

        if not ok:
            print(f"❌ Matrícula não encontrada: {matricula}")
            continue

        preencher_por_label("Data do Afastamento", data_afastamento)
        preencher_por_label("Dias de Afastamento", dias)
        preencher_por_label("CID", cid)
        preencher_por_label("Motivo do Afastamento", motivo)
        preencher_por_label("Informado por", INFORMADO_POR)
        preencher_por_label("Observação", observacao)

        driver.find_element(By.TAG_NAME, "body").send_keys(Keys.ESCAPE)
        time.sleep(1)

        print("✅ Dados preenchidos na tela.")

        if CONFIRMACAO_MANUAL:
            input("Confira no sistema. Se estiver correto, pressione ENTER para CONFIRMAR...")

        confirmar_afastamento()

        aba.update_cell(numero_linha, COL_STATUS + 1, "OK")
        print("✅ STATUS atualizado para OK na planilha.")

        mover_arquivo_atestado(matricula, data_afastamento)

        print(f"✅ Afastamento lançado: {matricula}")

    except Exception as e:
        print(f"❌ Erro na matrícula {matricula}: {e}")
        input("Pressione ENTER para continuar...")


print("\n🏁 FINALIZADO")
driver.quit()
