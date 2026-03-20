"""
REINSにログインし、各ページのHTMLを保存するスクリプト。
.envにログイン情報を設定してから実行してください。
"""

import os
import time
from pathlib import Path
from dotenv import load_dotenv
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager

load_dotenv()

REINS_URL = os.getenv("REINS_URL", "https://system.reins.jp/")
LOGIN_ID = os.getenv("REINS_LOGIN_ID")
PASSWORD = os.getenv("REINS_PASSWORD")

HTML_DIR = Path("html_pages")
HTML_DIR.mkdir(exist_ok=True)


def create_driver():
    options = Options()
    # options.add_argument("--headless")  # デバッグ時はコメントアウト
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--window-size=1920,1080")
    service = Service(ChromeDriverManager().install())
    return webdriver.Chrome(service=service, options=options)


def save_page(driver, filename):
    filepath = HTML_DIR / filename
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(driver.page_source)
    print(f"保存: {filepath}")


def login(driver):
    wait = WebDriverWait(driver, 15)

    # Step 1: トップページにアクセス
    driver.get(REINS_URL)
    time.sleep(2)
    save_page(driver, "01_top_page.html")

    # Step 2: 「ログイン」リンクをクリック
    login_link = wait.until(EC.element_to_be_clickable((By.ID, "login-button")))
    login_link.click()
    time.sleep(3)
    save_page(driver, "02_login_form.html")

    # Step 3: ログインフォームに入力（Nuxt.js SPA）
    try:
        # ユーザID入力
        id_input = wait.until(EC.presence_of_element_located(
            (By.CSS_SELECTOR, "input.p-textbox-input[type='text']")))
        id_input.clear()
        id_input.send_keys(LOGIN_ID)
        time.sleep(0.5)

        # パスワード入力
        pw_input = driver.find_element(By.CSS_SELECTOR, "input.p-textbox-input[type='password']")
        pw_input.clear()
        pw_input.send_keys(PASSWORD)
        time.sleep(0.5)

        # 「所属機構の規程及びガイドラインを遵守します」チェックボックスをクリック
        compliance_checkbox = driver.find_elements(By.CSS_SELECTOR, ".custom-control-label")
        for label in compliance_checkbox:
            if "遵守" in label.text:
                label.click()
                break
        time.sleep(1)

        save_page(driver, "03_login_filled.html")

        # ログインボタンをクリック（disabledが解除されるのを待つ）
        login_btn = wait.until(EC.element_to_be_clickable(
            (By.CSS_SELECTOR, "button.btn-primary")))
        login_btn.click()
        time.sleep(5)

        save_page(driver, "04_after_login.html")
        print(f"ログイン後URL: {driver.current_url}")
        print("ログイン完了")

    except Exception as e:
        print(f"ログインエラー: {e}")
        save_page(driver, "error_login.html")
        raise


def navigate_to_search(driver):
    """メインメニューから売買物件検索ページへ遷移"""
    wait = WebDriverWait(driver, 15)

    # 「売買 物件検索」ボタンをクリック
    buttons = driver.find_elements(By.CSS_SELECTOR, "button.btn-primary")
    for btn in buttons:
        if "売買" in btn.text and "検索" in btn.text:
            btn.click()
            break
    time.sleep(5)
    save_page(driver, "05_search_page.html")
    print(f"検索ページURL: {driver.current_url}")
    print("検索ページに遷移")


def fill_search_form(driver, ku_name="千代田区"):
    """検索条件を入力して検索実行"""
    wait = WebDriverWait(driver, 15)
    from selenium.webdriver.support.ui import Select

    # 物件種別１で「売マンション」を選択 (value="03")
    # IDは動的なので、ラベル「物件種別１」の近くのselectを探す
    selects = driver.find_elements(By.CSS_SELECTOR, "select.p-selectbox-input")
    for sel in selects:
        options = sel.find_elements(By.TAG_NAME, "option")
        option_texts = [opt.text for opt in options]
        if "売マンション" in option_texts:
            Select(sel).select_by_value("03")
            print("物件種別１: 売マンション を選択")
            break
    time.sleep(1)

    # 都道府県名を入力（「東京都」）
    labels = driver.find_elements(By.CSS_SELECTOR, ".p-label-title")
    for label in labels:
        if "都道府県名" in label.text:
            parent = label.find_element(By.XPATH, "../..")
            text_input = parent.find_element(By.CSS_SELECTOR, "input.p-textbox-input")
            text_input.clear()
            text_input.send_keys("東京都")
            print("都道府県名: 東京都")
            break
    time.sleep(0.5)

    # 所在地名１を入力
    for label in labels:
        if "所在地名１" in label.text:
            parent = label.find_element(By.XPATH, "../..")
            text_input = parent.find_element(By.CSS_SELECTOR, "input.p-textbox-input")
            text_input.clear()
            text_input.send_keys(ku_name)
            print(f"所在地名１: {ku_name}")
            break
    time.sleep(0.5)

    # 専有面積の下限を45に設定
    for label in labels:
        if "専有面積" in label.text:
            parent = label.find_element(By.XPATH, "../..")
            area_inputs = parent.find_elements(By.CSS_SELECTOR, "input.p-textbox-input")
            if area_inputs:
                area_inputs[0].clear()
                area_inputs[0].send_keys("45")
                print("専有面積: 45㎡以上")
            break
    time.sleep(0.5)

    save_page(driver, "06_search_filled.html")

    # 検索ボタンをクリック
    buttons = driver.find_elements(By.CSS_SELECTOR, "button.btn-primary")
    for btn in buttons:
        if "検索" == btn.text.strip():
            btn.click()
            print("検索を実行")
            break
    time.sleep(5)

    save_page(driver, "07_search_results.html")
    print(f"検索結果URL: {driver.current_url}")


def save_detail_page(driver):
    """検索結果から最初の「売主」物件の詳細を開いてHTMLを保存"""
    # 各行は .p-table-body-row で構成
    rows = driver.find_elements(By.CSS_SELECTOR, ".p-table-body-row")
    print(f"検索結果: {len(rows)}行")

    for i, row in enumerate(rows):
        row_text = row.text
        if "売主" in row_text:
            # この行の「詳細」ボタンをクリック
            buttons = row.find_elements(By.CSS_SELECTOR, "button.btn-outline")
            for btn in buttons:
                if btn.text.strip() == "詳細":
                    print(f"行{i+1}: 売主物件の詳細をクリック")
                    btn.click()
                    time.sleep(5)
                    save_page(driver, "08_detail_page.html")
                    print(f"詳細ページURL: {driver.current_url}")
                    return
    print("売主物件が見つかりませんでした")


def main():
    if not LOGIN_ID or not PASSWORD:
        print("エラー: .envにREINS_LOGIN_IDとREINS_PASSWORDを設定してください")
        return

    driver = create_driver()
    try:
        login(driver)
        navigate_to_search(driver)
        fill_search_form(driver, "千代田区")
        save_detail_page(driver)

        print("\n--- HTMLの保存が完了しました ---")
        print(f"保存先: {HTML_DIR.absolute()}")

    finally:
        driver.quit()


if __name__ == "__main__":
    main()
