"""
REINS スクレイピング メインスクリプト
東京23区の売マンション（専有面積45㎡以上）の売主物件情報を取得する
"""

import argparse
import csv
import sys
from pathlib import Path

from src.config import LOGIN_ID, PASSWORD, KU_LIST_CSV, OUTPUT_CSV, OUTPUT_COLUMNS
from src.scraper import (
    create_driver,
    login,
    navigate_to_search,
    fill_search_and_execute,
    process_search_results,
    return_to_main_menu,
    recover_to_main_menu,
)


def load_existing_phones():
    """output.csvから既存の電話番号セットを構築"""
    phones = set()
    if OUTPUT_CSV.exists():
        with open(OUTPUT_CSV, "r", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            for row in reader:
                phone = row.get("担当者電話番号", "").strip()
                if phone:
                    phones.add(phone)
    print(f"既存レコード: {len(phones)}件")
    return phones


def load_ku_list():
    """23区リストを読み込み"""
    ku_list = []
    with open(KU_LIST_CSV, "r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            ku_list.append(row["区名"].strip())
    return ku_list


def init_output_csv():
    """output.csvが無ければヘッダー付きで作成"""
    if not OUTPUT_CSV.exists():
        OUTPUT_CSV.parent.mkdir(parents=True, exist_ok=True)
        with open(OUTPUT_CSV, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(OUTPUT_COLUMNS)


def create_write_row_func():
    """CSVに1行追記する関数を返す"""
    def write_row(record):
        with open(OUTPUT_CSV, "a", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)
            writer.writerow([record[col] for col in OUTPUT_COLUMNS])
    return write_row


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--test", action="store_true", help="テストモード: 最初の1区のみ実行")
    parser.add_argument("--ku", type=str, help="特定の区のみ実行（例: 千代田区）")
    args = parser.parse_args()

    if not LOGIN_ID or not PASSWORD:
        print("エラー: .envにREINS_LOGIN_IDとREINS_PASSWORDを設定してください")
        sys.exit(1)

    # Step 1: 初期化
    existing_phones = load_existing_phones()
    ku_list = load_ku_list()

    if args.ku:
        ku_list = [args.ku]
    elif args.test:
        ku_list = ku_list[:1]
    init_output_csv()
    write_row = create_write_row_func()

    print(f"対象: {len(ku_list)}区")
    print(f"区リスト: {', '.join(ku_list)}")
    print()

    # ブラウザ起動
    driver = create_driver()

    try:
        # Step 2: ログイン
        login(driver)

        # Step 3: 23区ループ
        for i, ku_name in enumerate(ku_list):
            print(f"\n{'='*50}")
            print(f"[{i+1}/{len(ku_list)}] {ku_name}")
            print(f"{'='*50}")

            try:
                # Step 4: メインメニューから検索フォームへ遷移（毎回）
                if i > 0:
                    return_to_main_menu(driver)
                navigate_to_search(driver)

                # Step 5: 検索条件入力・実行
                fill_search_and_execute(driver, ku_name)

                # Step 6: 検索結果処理
                process_search_results(driver, ku_name, existing_phones, write_row)

            except Exception as e:
                print(f"  エラー: {e}")
                print(f"  {ku_name}をスキップします")
                try:
                    recover_to_main_menu(driver)
                    navigate_to_search(driver)
                except Exception:
                    print("  復帰に失敗。ログインからやり直します。")
                    login(driver)

        print(f"\n{'='*50}")
        print("全区の処理が完了しました")
        print(f"出力ファイル: {OUTPUT_CSV}")
        print(f"取得済み電話番号: {len(existing_phones)}件")

    finally:
        driver.quit()


if __name__ == "__main__":
    main()
