import time
import json
import pandas as pd
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

# Optioneel: gebruik webdriver-manager zodat je geen chromedriver-pad hoeft op te geven
# pip install webdriver-manager
try:
    from webdriver_manager.chrome import ChromeDriverManager
    SERVICE = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=SERVICE)
except Exception:
    # fallback: gebruik lokale chromedriver in PATH
    driver = webdriver.Chrome()

URL = "https://www.openvc.app/country/Netherlands"
driver.get(URL)

wait = WebDriverWait(driver, 15)

def scroll_to_bottom():
    last_height = driver.execute_script("return document.body.scrollHeight")
    while True:
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(1.0)
        new_height = driver.execute_script("return document.body.scrollHeight")
        if new_height == last_height:
            break
        last_height = new_height

# wacht tot iets van de lijst geladen is
wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))
scroll_to_bottom()
time.sleep(1)

# gebruik BeautifulSoup op de volledig gerenderde pagina
soup = BeautifulSoup(driver.page_source, "html.parser")

results = []
seen = set()

# Zoek alle containers die mogelijk een investor-item zijn.
# Meerdere fallbacks: elementen met data-label attributen of typische classes.
candidates = soup.select("[data-label='Investor name'], .nameCell, .investor-card, .investor-row, .result-item")

for cand in candidates:
    # probeer het parent-card te vinden (heuristiek: zoek omhoog tot je een element met meerdere data-labels vindt)
    node = cand
    for _ in range(4):
        # als node zelf meerdere gewenste velden bevat, stop
        if node.select_one("[data-label='Investor name']") or node.select_one("[data-label='Check size']") or node.select_one("[data-label='Funding stages']"):
            break
        if node.parent:
            node = node.parent
        else:
            break

    # Investor name
    name_el = node.select_one("[data-label='Investor name']") or node.select_one(".nameCell")
    name = name_el.get_text(separator=" ", strip=True) if name_el else ""
    if not name or name in seen:
        continue
    seen.add(name)

    # Soort: tekst binnen dezelfde nameCell maar niet de naam zelf (heuristiek)
    soort = ""
    if name_el and "nameCell" in (name_el.get("class") or []):
        # zoek child divs/spans that are not the main name
        for child in name_el.find_all(["div", "span"], recursive=False):
            txt = child.get_text(strip=True)
            if txt and txt != name:
                soort = txt
                break
        # fallback: zoek in name_el alles and remove name from text
        if not soort:
            full = name_el.get_text(" ", strip=True)
            soort = full.replace(name, "").strip()

    # Check size
    cs_el = node.select_one("[data-label='Check size']")
    check_size = cs_el.get_text(strip=True) if cs_el else ""

    # Funding stages (badges inside data-label container or badges classes)
    stages = []
    fs_container = node.select_one("[data-label='Funding stages']")
    if fs_container:
        badges = fs_container.select(".badge.badge-primary.mr-1.mb-1, .badge.badge-primary")
        for b in badges:
            t = b.get_text(strip=True)
            if t:
                stages.append(t)
    else:
        # fallback: any badges in node
        for b in node.select(".badge.badge-primary.mr-1.mb-1, .badge.badge-primary"):
            t = b.get_text(strip=True)
            if t:
                stages.append(t)

    # Funding requirement
    fr_el = node.select_one(".criteriaCell[data-label='Funding requirement']") or node.select_one("[data-label='Funding requirement']")
    funding_requirement = fr_el.get_text(" ", strip=True) if fr_el else ""

    results.append({
        "name": name,
        "soort": soort,
        "check_size": check_size,
        "funding_stages": stages,
        "funding_requirement": funding_requirement
    })

# opslaan en tonen
df = pd.DataFrame(results)
df.to_csv("openvc_netherlands_investors.csv", index=False)
with open("openvc_netherlands_investors.json", "w", encoding="utf-8") as f:
    json.dump(results, f, ensure_ascii=False, indent=2)

print(f"Gevonden records: {len(results)}")
print(df.head())

driver.quit()