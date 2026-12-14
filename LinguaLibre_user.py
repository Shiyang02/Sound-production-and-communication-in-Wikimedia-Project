
import requests
import pandas as pd
import time
import os
from datetime import datetime, timezone
from requests.exceptions import RequestException

# ============================================================
# 1. 文件路径：自动使用脚本所在文件夹
# ============================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

OUTPUT_CSV = os.path.join(
    BASE_DIR,
    "lingua_libre_user_distribution.csv"
)

OUTPUT_FAILED = os.path.join(
    BASE_DIR,
    "lingua_libre_user_failed.csv"
)

# ============================================================
# 2. API 设置
# ============================================================

API_URL = "https://commons.wikimedia.org/w/api.php"

ROOT_CATEGORY = (
    "Category:Lingua Libre pronunciation by user"
)

BATCH_SIZE = 20
REQUEST_INTERVAL = 2
MAX_RETRIES = 8

COLLECTED_AT = datetime.now(
    timezone.utc
).strftime("%Y-%m-%d %H:%M:%S UTC")

session = requests.Session()

session.headers.update({
    "User-Agent": (
        "LinguaLibreResearch/1.0 "
        "(academic research)"
    )
})


# ============================================================
# 3. 通用请求函数
# ============================================================

def api_request(params):

    for attempt in range(MAX_RETRIES):

        try:

            response = session.get(
                API_URL,
                params=params,
                timeout=60
            )

            if response.status_code in (
                429, 500, 502, 503, 504
            ):

                retry_after = response.headers.get(
                    "Retry-After"
                )

                if retry_after:
                    try:
                        wait = float(retry_after)
                    except ValueError:
                        wait = min(
                            2 ** (attempt + 1),
                            120
                        )
                else:
                    wait = min(
                        2 ** (attempt + 1),
                        120
                    )

                print(
                    f"HTTP {response.status_code}，"
                    f"等待 {wait:.1f} 秒后重试"
                )

                time.sleep(wait)
                continue

            response.raise_for_status()

            data = response.json()

            if "error" in data:
                raise RuntimeError(data["error"])

            return data

        except (
            RequestException,
            ValueError,
            RuntimeError
        ) as e:

            if attempt == MAX_RETRIES - 1:
                raise

            wait = min(
                2 ** (attempt + 1),
                120
            )

            print(
                f"请求异常：{e}\n"
                f"等待 {wait} 秒后重试"
            )

            time.sleep(wait)

    raise RuntimeError("超过最大重试次数")


# ============================================================
# 4. 获取全部用户子分类
# ============================================================

def get_user_categories():

    categories = []
    continuation = {}

    print("开始读取 Lingua Libre 用户分类……")

    while True:

        params = {
            "action": "query",
            "list": "categorymembers",
            "cmtitle": ROOT_CATEGORY,
            "cmtype": "subcat",
            "cmlimit": "max",
            "format": "json",
            "formatversion": 2
        }

        params.update(continuation)

        data = api_request(params)

        members = data.get(
            "query", {}
        ).get("categorymembers", [])

        for member in members:

            title = member.get("title", "")

            prefix = "Category:Lingua Libre pronunciation by "

            if title.startswith(prefix):

                username = title[len(prefix):]

                categories.append({
                    "username": username,
                    "category_name": title
                })

        continuation = data.get("continue", {})

        print(
            f"已读取用户分类：{len(categories)}"
        )

        if not continuation:
            break

        time.sleep(REQUEST_INTERVAL)

    # 按分类名称去重
    unique = {}

    for item in categories:
        unique[item["category_name"]] = item

    categories = list(unique.values())

    print(
        f"\n用户分类读取完成，共 {len(categories)} 个。"
    )

    return categories


# ============================================================
# 5. 批量读取分类文件数量
# ============================================================

def get_category_info(categories):

    results = []
    failed = []

    total = len(categories)

    for start in range(0, total, BATCH_SIZE):

        batch = categories[
            start:start + BATCH_SIZE
        ]

        titles = "|".join(
            item["category_name"]
            for item in batch
        )

        params = {
            "action": "query",
            "titles": titles,
            "prop": "categoryinfo",
            "format": "json",
            "formatversion": 2
        }

        print(
            f"\n读取分类信息："
            f"{start + 1}—{min(start + BATCH_SIZE, total)}"
            f"/{total}"
        )

        try:

            data = api_request(params)

            pages = data.get(
                "query", {}
            ).get("pages", [])

            page_map = {
                page.get("title"): page
                for page in pages
            }

            for item in batch:

                title = item["category_name"]
                page = page_map.get(title, {})

                if not page or "missing" in page:

                    failed.append({
                        "username": item["username"],
                        "category_name": title,
                        "error": "分类页面不存在或未返回"
                    })

                    continue

                info = page.get("categoryinfo")

                if info is None:

                    failed.append({
                        "username": item["username"],
                        "category_name": title,
                        "error": "未返回 categoryinfo"
                    })

                    continue

                results.append({

                    "username": item["username"],

                    "category_name": title,

                    "file_count": int(
                        info.get("files", 0)
                    ),

                    "category_pages": int(
                        info.get("pages", 0)
                    ),

                    "category_subcats": int(
                        info.get("subcats", 0)
                    ),

                    "category_size": int(
                        info.get("size", 0)
                    ),

                    "category_url": (
                        "https://commons.wikimedia.org/wiki/"
                        + title.replace(" ", "_")
                    ),

                    "collected_at": COLLECTED_AT,

                    "status": "success"
                })

        except Exception as e:

            for item in batch:

                failed.append({
                    "username": item["username"],
                    "category_name": item["category_name"],
                    "error": str(e)
                })

        time.sleep(REQUEST_INTERVAL)

    return results, failed


# ============================================================
# 6. 主程序
# ============================================================

if __name__ == "__main__":

    print("=" * 60)
    print("Lingua Libre 用户贡献分布采集")
    print("采集时间：", COLLECTED_AT)
    print("=" * 60)

    categories = get_user_categories()

    results, failed = get_category_info(
        categories
    )

    df = pd.DataFrame(results)

    failed_df = pd.DataFrame(
        failed,
        columns=[
            "username",
            "category_name",
            "error"
        ]
    )

    if not df.empty:

        df = df.sort_values(
            "file_count",
            ascending=False
        )

        df.to_csv(
            OUTPUT_CSV,
            index=False,
            encoding="utf-8-sig"
        )

    failed_df.to_csv(
        OUTPUT_FAILED,
        index=False,
        encoding="utf-8-sig"
    )

    print("\n" + "=" * 60)
    print("采集完成")
    print("=" * 60)

    print("用户分类总数：", len(categories))
    print("成功读取：", len(df))
    print("失败记录：", len(failed_df))

    if not df.empty:

        print(
            "非空用户分类：",
            int((df["file_count"] > 0).sum())
        )

        print(
            "空用户分类：",
            int((df["file_count"] == 0).sum())
        )

        print(
            "分类文件数之和：",
            int(df["file_count"].sum())
        )

        print("\n贡献量排名前十：")

        print(
            df[
                ["username", "file_count"]
            ].head(10).to_string(index=False)
        )

    print("\n输出文件：")
    print(OUTPUT_CSV)
    print(OUTPUT_FAILED)
