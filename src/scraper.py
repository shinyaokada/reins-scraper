import re
import time
from datetime import datetime

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager

from src.config import REINS_URL, LOGIN_ID, PASSWORD

PHONE_PATTERN = re.compile(r"\d{2,4}-\d{2,4}-\d{3,4}")


def create_driver():
    options = Options()
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--window-size=1920,1080")
    service = Service(ChromeDriverManager().install())
    return webdriver.Chrome(service=service, options=options)


# ── Step 2: ログイン ──

def login(driver):
    wait = WebDriverWait(driver, 15)

    # 2-1. トップページ
    driver.get(REINS_URL)
    time.sleep(2)

    # 2-2. ログインページへ
    login_link = wait.until(EC.element_to_be_clickable((By.ID, "login-button")))
    login_link.click()
    time.sleep(3)

    # 2-3. ユーザID
    id_input = wait.until(EC.presence_of_element_located(
        (By.CSS_SELECTOR, "input.p-textbox-input[type='text']")))
    id_input.clear()
    id_input.send_keys(LOGIN_ID)
    time.sleep(0.5)

    # 2-4. パスワード
    pw_input = driver.find_element(By.CSS_SELECTOR, "input.p-textbox-input[type='password']")
    pw_input.clear()
    pw_input.send_keys(PASSWORD)
    time.sleep(0.5)

    # 2-5. 規程遵守チェック
    labels = driver.find_elements(By.CSS_SELECTOR, ".custom-control-label")
    for label in labels:
        if "遵守" in label.text:
            label.click()
            break
    time.sleep(1)

    # 2-6. ログインボタン
    login_btn = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, "button.btn-primary")))
    login_btn.click()
    time.sleep(5)

    print(f"ログイン完了: {driver.current_url}")


# ── Step 4: 検索フォームへ遷移 ──

def navigate_to_search(driver):
    """メインメニューから売買物件検索へ遷移"""
    wait = WebDriverWait(driver, 15)

    # メインメニューにいることを確認（いなければログインからやり直す）
    try:
        wait.until(lambda d: "GKG003100" in d.current_url or "GKG" in d.current_url)
    except Exception:
        # メインメニューにいない場合、ログインからやり直す
        login(driver)

    buttons = driver.find_elements(By.CSS_SELECTOR, "button.btn-primary")
    for btn in buttons:
        if "売買" in btn.text and "検索" in btn.text:
            btn.click()
            break
    time.sleep(5)

    # 検索フォームに到達したか確認
    try:
        wait.until(lambda d: "GBK001210" in d.current_url)
    except Exception:
        print("  警告: 検索フォームへの遷移に失敗。再試行します。")
        login(driver)
        buttons = driver.find_elements(By.CSS_SELECTOR, "button.btn-primary")
        for btn in buttons:
            if "売買" in btn.text and "検索" in btn.text:
                btn.click()
                break
        time.sleep(5)

    print(f"  検索フォームへ遷移: {driver.current_url}")


# ── Step 5: 検索条件入力・実行 ──

def _find_label(driver, label_text):
    """ラベルテキストからラベル要素を見つける"""
    labels = driver.find_elements(By.CSS_SELECTOR, ".p-label-title")
    for label in labels:
        if label_text in label.text:
            return label
    return None


def _input_near_label(driver, label_text, value):
    """ラベル近傍のテキスト入力に値を設定"""
    label = _find_label(driver, label_text)
    if not label:
        print(f"  警告: ラベル「{label_text}」が見つかりません")
        return
    parent = label.find_element(By.XPATH, "../..")
    text_input = parent.find_element(By.CSS_SELECTOR, "input.p-textbox-input")
    text_input.clear()
    text_input.send_keys(value)
    time.sleep(0.5)


def fill_search_and_execute(driver, ku_name):
    # 5-1. 物件種別１ → 売マンション
    selects = driver.find_elements(By.CSS_SELECTOR, "select.p-selectbox-input")
    for sel in selects:
        options = sel.find_elements(By.TAG_NAME, "option")
        if any("売マンション" in opt.text for opt in options):
            Select(sel).select_by_value("03")
            break
    time.sleep(1)

    # 5-2. 都道府県名
    _input_near_label(driver, "都道府県名", "東京都")

    # 5-3. 所在地名１
    _input_near_label(driver, "所在地名１", ku_name)

    # 5-4. 専有面積（下限）
    label = _find_label(driver, "専有面積")
    if label:
        parent = label.find_element(By.XPATH, "../..")
        area_inputs = parent.find_elements(By.CSS_SELECTOR, "input.p-textbox-input")
        if area_inputs:
            area_inputs[0].clear()
            area_inputs[0].send_keys("45")
            time.sleep(0.5)

    # 5-5. 検索ボタン
    buttons = driver.find_elements(By.CSS_SELECTOR, "button.btn-primary")
    for btn in buttons:
        if btn.text.strip() == "検索":
            btn.click()
            break
    time.sleep(5)

    print(f"  検索実行完了: {driver.current_url}")


# ── Step 6: 検索結果の処理 ──

def get_total_count(driver):
    """検索結果の総件数を取得"""
    try:
        body_text = driver.find_element(By.TAG_NAME, "body").text
        m = re.search(r"(\d+)件[)）]", body_text)
        if m:
            return int(m.group(1))
    except Exception:
        pass
    return 0


def process_search_results(driver, ku_name, existing_phones, write_row_func):
    """検索結果の全ページを処理する"""
    total = get_total_count(driver)
    print(f"  {ku_name}: {total}件ヒット")
    if total == 0:
        return

    page_num = 1
    while True:
        print(f"  ページ {page_num} を処理中...")
        new_count = process_current_page(driver, ku_name, existing_phones, write_row_func)
        print(f"    → {new_count}件 新規取得")

        # 6-3. 次ページへ遷移
        if not go_to_next_page(driver):
            break
        page_num += 1


def process_current_page(driver, ku_name, existing_phones, write_row_func):
    """現在ページの全行を処理（インデックスベース）"""
    new_count = 0
    processed_index = 0

    while True:
        # 毎回DOMから行を再取得（stale element対策）
        rows = driver.find_elements(By.CSS_SELECTOR, ".p-table-body-row")
        if processed_index >= len(rows):
            break

        row = rows[processed_index]
        processed_index += 1

        try:
            row_text = row.text
        except Exception:
            continue

        # 判定1: 売主チェック
        if "売主" not in row_text:
            continue

        # 判定2: 電話番号重複チェック
        phones_in_row = PHONE_PATTERN.findall(row_text)
        if phones_in_row and phones_in_row[-1] in existing_phones:
            continue

        # 詳細ボタンをクリック
        detail_btn = None
        try:
            buttons = row.find_elements(By.CSS_SELECTOR, "button.btn-outline")
            for btn in buttons:
                if btn.text.strip() == "詳細":
                    detail_btn = btn
                    break
        except Exception:
            continue

        if not detail_btn:
            continue

        try:
            # ボタンが画面外の場合があるのでスクロールしてからクリック
            driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", detail_btn)
            time.sleep(0.5)
            detail_btn.click()
            time.sleep(5)

            # Step 7: 詳細ページ処理
            record = extract_detail(driver, ku_name)
            if record and record["担当者電話番号"]:
                write_row_func(record)
                existing_phones.add(record["担当者電話番号"])
                new_count += 1
                print(f"    [{processed_index}] {record['会社名']} / {record['物件名']}")
            else:
                print(f"    [{processed_index}] 電話番号なし、スキップ")

        except Exception as e:
            print(f"    [{processed_index}] 詳細取得エラー: {e}")

        # Step 8: 一覧に戻る
        driver.back()
        time.sleep(3)

        # 一覧の再読み込み確認
        try:
            WebDriverWait(driver, 15).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, ".p-table-body-row")))
        except Exception:
            print("    警告: 一覧への復帰に失敗。リロードを試みます。")
            driver.refresh()
            time.sleep(5)

    return new_count


def go_to_next_page(driver):
    """次ページへ遷移。遷移できたらTrue、なければFalse"""
    try:
        # 「Go to next page」ボタンを直接探す
        next_buttons = driver.find_elements(
            By.CSS_SELECTOR, ".p-pagination [aria-label='Go to next page']")
        if not next_buttons:
            return False

        next_btn = next_buttons[0]
        # 親のpage-itemがdisabledかチェック
        parent_li = next_btn.find_element(By.XPATH, "..")
        if "disabled" in (parent_li.get_attribute("class") or ""):
            return False

        driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", next_btn)
        time.sleep(0.5)
        next_btn.click()
        time.sleep(3)
        return True

    except Exception:
        return False


# ── Step 7: 物件詳細ページ ──

def get_field_value(driver, label_text):
    """ラベルテキストから値を取得する共通関数

    DOM構造:
      <div class="p-label">
        <span class="p-label-title">ラベル</span>
      </div>
      <div class="row">
        <div class="col">値</div>
      </div>

    p-label-title → ../(p-label) → 次の兄弟要素(div.row) → div.col
    """
    labels = driver.find_elements(By.CSS_SELECTOR, ".p-label-title")
    for label in labels:
        if label.text.strip() == label_text:
            try:
                # p-label-title → 親のdiv.p-label
                p_label = label.find_element(By.XPATH, "..")
                # div.p-label の次の兄弟要素 div.row
                value_row = p_label.find_element(By.XPATH, "following-sibling::div[contains(@class,'row')]")
                value_col = value_row.find_element(By.CSS_SELECTOR, "[class*='col']")

                text = value_col.text.strip()
                if text:
                    return text

                # テキストがない場合、<a>タグを確認（メールアドレス等）
                a_tags = value_col.find_elements(By.TAG_NAME, "a")
                if a_tags:
                    href = a_tags[0].get_attribute("href") or ""
                    if href.startswith("mailto:"):
                        return href.replace("mailto:", "")
                    return a_tags[0].text.strip()
            except Exception:
                pass
    return ""


def extract_detail(driver, ku_name):
    """詳細ページから必要情報を取得"""
    # 7-3-1. 会社名
    company = get_field_value(driver, "商号")

    # 7-3-2. 物件名
    property_name = get_field_value(driver, "建物名")

    # 7-3-3. 担当者名
    contact_name = get_field_value(driver, "物件問合せ担当者")

    # 7-3-4. 担当者電話番号（3段階フォールバック）
    contact_phone = get_field_value(driver, "物件担当者電話番号")
    if not contact_phone:
        contact_phone = get_field_value(driver, "問合せ先電話番号")
    if not contact_phone:
        contact_phone = get_field_value(driver, "代表電話番号")

    # 7-3-5. メールアドレス
    contact_email = get_field_value(driver, "Ｅメールアドレス")

    return {
        "会社名": company,
        "物件名": property_name,
        "担当者名": contact_name,
        "担当者電話番号": contact_phone,
        "担当者メールアドレス": contact_email,
        "区名": ku_name,
        "取得日時": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


# ── Step 9: 次の区の検索 ──

def return_to_main_menu(driver):
    """メインメニューに戻る（ログインからやり直す確実な方法）"""
    login(driver)


def recover_to_main_menu(driver):
    """エラー時にメインメニューに復帰する"""
    try:
        body_text = driver.find_element(By.TAG_NAME, "body").text
        if "不適切な画面操作" in body_text:
            links = driver.find_elements(By.CSS_SELECTOR, "a.btn-outline")
            for link in links:
                if "メインメニュー" in link.text:
                    link.click()
                    time.sleep(3)
                    return True
    except Exception:
        pass

    # 最終手段: ログインからやり直す
    login(driver)
    return True
