
import requests
import pandas as pd
import time
import re
import os
from datetime import datetime, timezone
from requests.exceptions import RequestException

# ============================================================
# 1. 文件与 API 设置
# ============================================================

INPUT_CSV = "lingua_libre_language_distribution.csv"

OUTPUT_COMPLETE = (
    "lingua_libre_language_distribution_complete.csv"
)
OUTPUT_QID = "lingua_libre_qid_categories.csv"
OUTPUT_FAILED = "lingua_libre_qid_failed.csv"

COMMONS_API = "https://commons.wikimedia.org/w/api.php"
WIKIDATA_API = "https://www.wikidata.org/w/api.php"

QID_ROOT = "Category:Lingua Libre language category by Qid"

BATCH_SIZE = 10
REQUEST_INTERVAL = 2
MAX_RETRIES = 8

session = requests.Session()
session.headers.update({
    "User-Agent": (
        "LinguaLibreResearchDataset/1.0 "
        "(academic research; contact: research@example.org)"
    )
})

COLLECTED_AT = datetime.now(timezone.utc).strftime(
    "%Y-%m-%d %H:%M:%S UTC"
)


# ============================================================
# 2. 通用请求函数：处理 429、503 和网络异常
# ============================================================

def api_request(url, params, max_retries=MAX_RETRIES):
    for attempt in range(max_retries):
        try:
            response = session.get(
                url,
                params=params,
                timeout=60
            )

            if response.status_code in (429, 500, 502, 503, 504):
                retry_after = response.headers.get("Retry-After")

                if retry_after:
                    try:
                        wait_time = float(retry_after)
                    except ValueError:
                        wait_time = 2 ** (attempt + 1)
                else:
                    wait_time = min(2 ** (attempt + 1), 120)

                print(
                    f"HTTP {response.status_code}，"
                    f"等待 {wait_time:.1f} 秒后重试 "
                    f"({attempt + 1}/{max_retries})"
                )

                time.sleep(wait_time)
                continue

            response.raise_for_status()
            data = response.json()

            if "error" in data:
                raise RuntimeError(
                    f"API 返回错误：{data['error']}"
                )

            return data

        except (
            RequestException,
            ValueError,
            RuntimeError
        ) as e:

            if attempt == max_retries - 1:
                raise

            wait_time = min(2 ** (attempt + 1), 120)

            print(
                f"请求异常：{e}\n"
                f"等待 {wait_time} 秒后重试 "
                f"({attempt + 1}/{max_retries})"
            )

            time.sleep(wait_time)

    raise RuntimeError("超过最大重试次数")


# ============================================================
# 3. 从 QID 根分类获取全部子分类
# ============================================================

def get_qid_categories():

    categories = []
    continuation = None

    print("\n开始读取 QID 根分类：")
    print(QID_ROOT)

    while True:

        params = {
            "action": "query",
            "list": "categorymembers",
            "cmtitle": QID_ROOT,
            "cmtype": "subcat",
            "cmlimit": "max",
            "format": "json",
            "formatversion": 2
        }

        if continuation:
            params["cmcontinue"] = continuation

        data = api_request(COMMONS_API, params)

        members = data.get(
            "query", {}
        ).get("categorymembers", [])

        for member in members:
            title = member.get("title", "")

            match = re.search(
                r"\((Q\d+)\)$",
                title
            )

            if match:
                categories.append({
                    "category_name": title,
                    "qid": match.group(1)
                })

        continuation = data.get(
            "continue", {}
        ).get("cmcontinue")

        print(
            f"已读取 {len(categories)} 个 QID 分类"
        )

        if not continuation:
            break

        time.sleep(REQUEST_INTERVAL)

    # 去重
    unique = {}
    for item in categories:
        unique[item["qid"]] = item

    categories = list(unique.values())

    print(
        f"\nQID 分类读取完成，共 {len(categories)} 个。"
    )

    if len(categories) != 38:
        print(
            "注意：当前读取数量与预期的38个不同，"
            "请检查根分类是否发生变化。"
        )

    return categories


# ============================================================
# 4. 批量获取 Commons 分类文件数
# ============================================================

def get_category_counts(categories):

    results = []
    failed = []

    for start in range(0, len(categories), BATCH_SIZE):

        batch = categories[start:start + BATCH_SIZE]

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
            f"\n读取分类数量："
            f"{start + 1}—{start + len(batch)}"
            f"/{len(categories)}"
        )

        try:
            data = api_request(COMMONS_API, params)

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

                if "missing" in page:
                    failed.append({
                        "category_name": title,
                        "qid": item["qid"],
                        "error": "分类页面不存在"
                    })
                    continue

                info = page.get("categoryinfo", {})

                if not info and "categoryinfo" not in page:
                    failed.append({
                        "category_name": title,
                        "qid": item["qid"],
                        "error": "未返回 categoryinfo"
                    })
                    continue

                results.append({
                    "category_name": title,
                    "qid": item["qid"],
                    "file_count": int(
                        info.get("files", 0)
                    ),
                    "category_size": int(
                        info.get("size", 0)
                    ),
                    "category_pages": int(
                        info.get("pages", 0)
                    ),
                    "category_subcats": int(
                        info.get("subcats", 0)
                    )
                })

        except Exception as e:

            for item in batch:
                failed.append({
                    "category_name": item["category_name"],
                    "qid": item["qid"],
                    "error": str(e)
                })

        time.sleep(REQUEST_INTERVAL)

    return results, failed


# ============================================================
# 5. 从 Wikidata 批量获取语言名称
# ============================================================

def get_wikidata_labels(qids):

    labels = {}
    failed = []

    for start in range(0, len(qids), 50):

        batch = qids[start:start + 50]

        params = {
            "action": "wbgetentities",
            "ids": "|".join(batch),
            "props": "labels",
            "languages": "en|zh|mul",
            "format": "json"
        }

        print(
            f"\n读取 Wikidata 标签："
            f"{start + 1}—{start + len(batch)}"
            f"/{len(qids)}"
        )

        try:
            data = api_request(WIKIDATA_API, params)

            entities = data.get("entities", {})

            for qid in batch:

                entity = entities.get(qid, {})
                entity_labels = entity.get("labels", {})

                # 优先英文，其次中文，再次 mul
                name = None

                for lang in ("en", "zh", "mul"):
                    if lang in entity_labels:
                        name = entity_labels[lang]["value"]
                        break

                # 如果以上语言都没有，使用任意可用标签
                if not name and entity_labels:
                    name = next(
                        iter(entity_labels.values())
                    ).get("value")

                if name:
                    labels[qid] = name
                else:
                    labels[qid] = ""

                    failed.append({
                        "qid": qid,
                        "error": "Wikidata 未返回语言标签"
                    })

        except Exception as e:

            for qid in batch:
                labels[qid] = ""

                failed.append({
                    "qid": qid,
                    "error": str(e)
                })

        time.sleep(REQUEST_INTERVAL)

    return labels, failed


# ============================================================
# 6. 整理 QID 分类数据
# ============================================================

def build_qid_dataset():

    categories = get_qid_categories()

    count_results, count_failed = get_category_counts(
        categories
    )

    qids = [
        item["qid"]
        for item in categories
    ]

    labels, label_failed = get_wikidata_labels(qids)

    count_map = {
        item["qid"]: item
        for item in count_results
    }

    category_map = {
        item["qid"]: item
        for item in categories
    }

    rows = []

    for qid in qids:

        category = category_map[qid]
        count = count_map.get(qid)

        if count is None:
            continue

        file_count = count["file_count"]

        rows.append({
            "language_code": "",
            "language_name": labels.get(qid, ""),
            "category_name": category["category_name"],
            "file_count": file_count,
            "category_url": (
                "https://commons.wikimedia.org/wiki/"
                + category["category_name"].replace(" ", "_")
            ),
            "collected_at": COLLECTED_AT,
            "is_empty": file_count == 0,
            "status": "success",
            "identifier": qid,
            "identifier_type": "Wikidata QID",
            "category_status": "active",
            "category_size": count["category_size"],
            "category_pages": count["category_pages"],
            "category_subcats": count["category_subcats"]
        })

    qid_df = pd.DataFrame(rows)

    # 汇总失败信息
    failed_rows = []

    for item in count_failed:
        failed_rows.append({
            "qid": item.get("qid", ""),
            "category_name": item.get("category_name", ""),
            "error": item.get("error", "")
        })

    for item in label_failed:
        failed_rows.append({
            "qid": item.get("qid", ""),
            "category_name": "",
            "error": item.get("error", "")
        })

    failed_df = pd.DataFrame(
        failed_rows,
        columns=["qid", "category_name", "error"]
    )

    return qid_df, failed_df


# ============================================================
# 7. 与原始 ISO CSV 合并
# ============================================================

def merge_datasets(qid_df):

    if not os.path.exists(INPUT_CSV):
        raise FileNotFoundError(
            f"找不到原始 CSV：{INPUT_CSV}"
        )

    original = pd.read_csv(
        INPUT_CSV,
        dtype={"language_code": str}
    )

    print("\n原始 CSV 信息：")
    print(f"原始行数：{len(original)}")

    # 识别 ISO 语言分类和旧分类
    original["identifier"] = (
        original["language_code"].fillna("")
    )

    original["identifier_type"] = "ISO 639-3"

    original["category_status"] = original[
        "category_name"
    ].astype(str).apply(
        lambda x: (
            "old"
            if "Old-Lingua Libre" in x
            else "active"
        )
    )

    # 增加补采数据需要的字段
    extra_columns = [
        "category_size",
        "category_pages",
        "category_subcats"
    ]

    for column in extra_columns:
        if column not in original.columns:
            original[column] = pd.NA

    # 对齐字段
    all_columns = list(dict.fromkeys(
        list(original.columns) + list(qid_df.columns)
    ))

    original = original.reindex(
        columns=all_columns
    )

    qid_df = qid_df.reindex(
        columns=all_columns
    )

    combined = pd.concat(
        [original, qid_df],
        ignore_index=True
    )

    # 标识分类是否为现行类别
    combined["category_status"] = (
        combined["category_status"].fillna("active")
    )

    # 排序：现行分类在前，旧分类在后
    combined["_sort_old"] = (
        combined["category_status"] == "old"
    ).astype(int)

    combined = combined.sort_values(
        by=["_sort_old", "identifier_type", "file_count"],
        ascending=[True, True, False]
    ).drop(
        columns=["_sort_old"]
    )

    combined.to_csv(
        OUTPUT_COMPLETE,
        index=False,
        encoding="utf-8-sig"
    )

    qid_df.to_csv(
        OUTPUT_QID,
        index=False,
        encoding="utf-8-sig"
    )

    print("\n合并完成。")
    print(f"原始数据行数：{len(original)}")
    print(f"QID 补采成功行数：{len(qid_df)}")
    print(f"合并后总行数：{len(combined)}")

    active = combined[
        combined["category_status"] == "active"
    ]

    old = combined[
        combined["category_status"] == "old"
    ]

    print("\n分类统计：")
    print(
        "现行 ISO 分类：",
        len(active[
            active["identifier_type"] == "ISO 639-3"
        ])
    )
    print(
        "现行 QID 分类：",
        len(active[
            active["identifier_type"] == "Wikidata QID"
        ])
    )
    print("旧分类：", len(old))

    print(
        "\n现行分类文件数合计（分类计数之和）：",
        pd.to_numeric(
            active["file_count"],
            errors="coerce"
        ).sum()
    )

    print("\n输出文件：")
    print(OUTPUT_COMPLETE)
    print(OUTPUT_QID)

    return combined


# ============================================================
# 8. 执行
# ============================================================

if __name__ == "__main__":

    print("开始补采 Lingua Libre QID 语言分类")
    print("统一采集时间：", COLLECTED_AT)

    qid_df, failed_df = build_qid_dataset()

    qid_df.to_csv(
        OUTPUT_QID,
        index=False,
        encoding="utf-8-sig"
    )

    failed_df.to_csv(
        OUTPUT_FAILED,
        index=False,
        encoding="utf-8-sig"
    )

    print("\nQID 分类补采结果：")
    print("成功：", len(qid_df))
    print("失败记录：", len(failed_df))

    combined = merge_datasets(qid_df)

    print("\n全部任务结束。")

    if len(failed_df) > 0:
        print(
            "\n注意：存在失败记录，"
            "请检查 lingua_libre_qid_failed.csv。"
        )
    else:
        print("\n所有 QID 分类均已成功读取。")
