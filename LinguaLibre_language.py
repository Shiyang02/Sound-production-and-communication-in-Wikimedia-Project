
import requests
import csv
import re
import time
import random
import os
import pycountry

from datetime import datetime, timezone
from email.utils import parsedate_to_datetime


# ==================================================
# 1. 基本设置
# ==================================================

API = "https://commons.wikimedia.org/w/api.php"

ROOT_CATEGORY = (
    "Category:Lingua Libre pronunciation by language"
)

USER_AGENT = (
    "LinguaLibreResearch/1.0 "
    "(mailto:51272300001@stu.ecnu.edu.cn)"
)

OUTPUT_FILE = "lingua_libre_language_distribution.csv"
FAILED_FILE = "lingua_libre_failed_categories.csv"

# 每批查询的分类数量
BATCH_SIZE = 10

# 每批之间等待时间（秒）
BATCH_DELAY = 10

# 最大重试次数
MAX_RETRIES = 8


session = requests.Session()
session.headers.update({
    "User-Agent": USER_AGENT,
    "Accept": "application/json"
})


# ==================================================
# 2. 时间与重试工具
# ==================================================

def current_time():
    return datetime.now(
        timezone.utc
    ).strftime("%Y-%m-%d %H:%M:%S UTC")


def get_retry_delay(response, attempt):
    """
    优先遵循服务器的 Retry-After。
    如果没有提供，则采用指数退避。
    """

    retry_after = response.headers.get("Retry-After")

    if retry_after:
        try:
            return max(5, float(retry_after))
        except ValueError:
            try:
                retry_date = parsedate_to_datetime(retry_after)
                now = datetime.now(timezone.utc)
                return max(
                    5,
                    (retry_date - now).total_seconds()
                )
            except Exception:
                pass

    return min(30 * (2 ** attempt), 600)


# ==================================================
# 3. Commons API 请求函数
# ==================================================

def api_request(params):
    """
    请求 Wikimedia Commons API。
    自动处理429、503、maxlag及网络异常。
    """

    request_params = params.copy()

    request_params["format"] = "json"
    request_params["formatversion"] = 2
    request_params["maxlag"] = 5

    for attempt in range(MAX_RETRIES):

        try:
            response = session.get(
                API,
                params=request_params,
                timeout=60
            )

            # 处理访问频率限制
            if response.status_code == 429:
                wait = get_retry_delay(response, attempt)

                print(
                    f"触发429限流，等待 {wait:.0f} 秒后重试"
                )

                time.sleep(wait + random.uniform(2, 5))
                continue

            # 处理服务器繁忙
            if response.status_code in (500, 502, 503, 504):
                wait = get_retry_delay(response, attempt)

                print(
                    f"服务器暂时不可用，等待 {wait:.0f} 秒"
                )

                time.sleep(wait + random.uniform(2, 5))
                continue

            response.raise_for_status()

            # 检查响应内容
            if not response.text.strip():
                raise RuntimeError("服务器返回空响应")

            try:
                data = response.json()
            except ValueError:
                print("非JSON响应内容：")
                print(response.text[:500])
                raise RuntimeError("服务器返回的不是合法JSON")

            # 处理 API 内部错误
            if "error" in data:

                error = data["error"]

                if error.get("code") == "maxlag":
                    wait = 15 + random.uniform(1, 5)

                    print(
                        f"数据库负载较高，等待 {wait:.0f} 秒"
                    )

                    time.sleep(wait)
                    continue

                raise RuntimeError(
                    f"Commons API 错误：{error}"
                )

            return data

        except requests.exceptions.RequestException as error:

            if attempt == MAX_RETRIES - 1:
                raise

            wait = min(30 * (2 ** attempt), 600)

            print(
                f"网络请求失败：{error}"
            )
            print(
                f"等待 {wait} 秒后重试"
            )

            time.sleep(wait + random.uniform(1, 5))

        except RuntimeError:
            raise

    raise RuntimeError(
        "多次重试仍然失败，请稍后重新运行"
    )


# ==================================================
# 4. 获取全部语言分类
# ==================================================

def get_language_categories():

    print("\n正在获取语言分类列表……")

    categories = []
    continuation = {}

    while True:

        params = {
            "action": "query",
            "list": "categorymembers",
            "cmtitle": ROOT_CATEGORY,
            "cmtype": "subcat",
            "cmlimit": "500"
        }

        params.update(continuation)

        data = api_request(params)

        members = data.get(
            "query", {}
        ).get("categorymembers", [])

        for item in members:
            categories.append(item["title"])

        print(
            f"已获取分类：{len(categories)}"
        )

        if "continue" not in data:
            break

        continuation = data["continue"]

        time.sleep(3)

    categories = sorted(set(categories))

    print(
        f"\n共发现 {len(categories)} 个语言子分类"
    )

    return categories


# ==================================================
# 5. 识别语言代码与名称
# ==================================================

def get_language_code(category):

    match = re.search(
        r"-([a-z]{3})$",
        category
    )

    if match:
        return match.group(1)

    return None


def get_language_name(code):

    try:
        language = pycountry.languages.get(
            alpha_3=code
        )

        if language:
            return language.name

    except Exception:
        pass

    return ""


# ==================================================
# 6. 批量获取分类文件数量
# ==================================================

def get_category_info_batch(categories):

    results = {}
    failed = []

    total = len(categories)

    for start in range(0, total, BATCH_SIZE):

        batch = categories[
            start:start + BATCH_SIZE
        ]

        print(
            f"\n正在读取分类 "
            f"{start + 1}—{min(start + BATCH_SIZE, total)}"
            f"/{total}"
        )

        try:

            data = api_request({
                "action": "query",
                "titles": "|".join(batch),
                "prop": "categoryinfo"
            })

            pages = data.get(
                "query", {}
            ).get("pages", [])

            for page in pages:

                title = page["title"]

                info = page.get(
                    "categoryinfo", {}
                )

                file_count = int(
                    info.get("files", 0)
                )

                results[title] = {
                    "file_count": file_count,
                    "is_empty": file_count == 0,
                    "status": "success"
                }

                print(
                    f"成功：{title} → {file_count}"
                )

            # 检查批次中是否有未返回的分类
            returned_titles = {
                page["title"] for page in pages
            }

            for category in batch:

                if category not in returned_titles:

                    failed.append({
                        "category_name": category,
                        "error": "API未返回该分类"
                    })

        except Exception as error:

            print(
                f"批量读取失败：{error}"
            )

            # 批量失败后，逐个补采
            print("开始逐个尝试本批次的分类……")

            for category in batch:

                try:

                    data = api_request({
                        "action": "query",
                        "titles": category,
                        "prop": "categoryinfo"
                    })

                    pages = data.get(
                        "query", {}
                    ).get("pages", [])

                    if not pages:
                        raise RuntimeError(
                            "API未返回分类信息"
                        )

                    page = pages[0]

                    info = page.get(
                        "categoryinfo", {}
                    )

                    file_count = int(
                        info.get("files", 0)
                    )

                    results[category] = {
                        "file_count": file_count,
                        "is_empty": file_count == 0,
                        "status": "success"
                    }

                    print(
                        f"补采成功：{category} → {file_count}"
                    )

                except Exception as individual_error:

                    print(
                        f"读取失败：{category}："
                        f"{individual_error}"
                    )

                    failed.append({
                        "category_name": category,
                        "error": str(individual_error)
                    })

                time.sleep(5)

        # 每批完成后保存一次，避免数据丢失
        save_results(results)

        save_failed(failed)

        if start + BATCH_SIZE < total:
            print(
                f"本批完成，等待 {BATCH_DELAY} 秒……"
            )

            time.sleep(
                BATCH_DELAY + random.uniform(1, 3)
            )

    return results, failed


# ==================================================
# 7. 保存成功结果
# ==================================================

def save_results(results):

    collected_at = current_time()

    with open(
        OUTPUT_FILE,
        "w",
        newline="",
        encoding="utf-8-sig"
    ) as file:

        fieldnames = [
            "language_code",
            "language_name",
            "category_name",
            "file_count",
            "category_url",
            "collected_at",
            "is_empty",
            "status"
        ]

        writer = csv.DictWriter(
            file,
            fieldnames=fieldnames
        )

        writer.writeheader()

        sorted_results = sorted(
            results.items(),
            key=lambda item: item[1]["file_count"],
            reverse=True
        )

        for category, info in sorted_results:

            code = get_language_code(category)

            if not code:
                continue

            writer.writerow({
                "language_code": code,
                "language_name": get_language_name(code),
                "category_name": category,
                "file_count": info["file_count"],
                "category_url": (
                    "https://commons.wikimedia.org/wiki/"
                    + category.replace(" ", "_")
                ),
                "collected_at": collected_at,
                "is_empty": info["is_empty"],
                "status": info["status"]
            })


# ==================================================
# 8. 保存失败分类
# ==================================================

def save_failed(failed):

    with open(
        FAILED_FILE,
        "w",
        newline="",
        encoding="utf-8-sig"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=[
                "category_name",
                "error"
            ]
        )

        writer.writeheader()
        writer.writerows(failed)


# ==================================================
# 9. 主程序
# ==================================================

def main():

    print("=" * 55)
    print("Lingua Libre 语言分布数据采集")
    print("=" * 55)

    print("采集时间：", current_time())

    # 获取语言分类
    categories = get_language_categories()

    # 筛选符合 ISO 639-3 三位代码格式的分类
    valid_categories = []
    skipped_categories = []

    for category in categories:

        code = get_language_code(category)

        if code:
            valid_categories.append(category)
        else:
            skipped_categories.append(category)

    print(
        "\n符合三位语言代码格式的分类：",
        len(valid_categories)
    )

    print(
        "其他分类：",
        len(skipped_categories)
    )

    # 获取文件数量
    results, failed = get_category_info_batch(
        valid_categories
    )

    # 最终保存
    save_results(results)
    save_failed(failed)

    # 统计
    empty_count = sum(
        1 for item in results.values()
        if item["is_empty"]
    )

    print("\n" + "=" * 55)
    print("采集结束")
    print("=" * 55)

    print("发现语言分类：", len(categories))
    print("符合代码格式：", len(valid_categories))
    print("成功读取：", len(results))
    print("空分类：", empty_count)
    print("读取失败：", len(failed))

    print("\n输出文件：")
    print(OUTPUT_FILE)
    print(FAILED_FILE)

    if skipped_categories:
        print("\n未纳入统计的分类：")

        for category in skipped_categories:
            print(category)


if __name__ == "__main__":
    main()
