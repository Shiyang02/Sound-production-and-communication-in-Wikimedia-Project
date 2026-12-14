# Lingua Libre 声音资源研究数据与代码说明

## 1. 项目简介

本仓库为硕士学位论文《抗争与重塑：维基媒体计划的声音生产与传播》提供电子附录，收录论文实证研究涉及的 SPARQL 查询代码、Python 数据采集脚本、原始查询结果及整理后的数据文件。

本研究以 Wikimedia Commons 中的 Lingua Libre 声音资源为主要考察对象，结合 Wikidata 的结构化数据，分析声音资源的生产主体、语言分类、资源规模及词形与音频之间的关联。

数据采集与整理工作主要分为三个部分：

1. **SPARQL 数据查询**：通过 Wikidata Query Service 获取维基媒体计划中相关实体、用户、媒体文件及词形与音频之间的关联数据。
2. **Lingua Libre 分类数据采集**：通过 Wikimedia Commons 分类体系和 API 获取 ISO 639-3 语言分类、QID 分类及其文件数量。
3. **用户分布与语言数据整理**：采集声音资源相关用户信息，整合不同类型的语言分类，并通过人工核查形成最终语言分布数据集。

仓库中的代码和数据文件按照上述数据采集及处理过程组织，构成论文相关实证分析的电子附录。

## 2. SPARQL 查询及结果

### 2.1 查询工具与数据来源

本研究使用 SPARQL 查询语言检索 Wikidata 中的结构化数据。Wikidata 提供专门的 SPARQL 查询服务 Wikidata Query Service（WDQS），支持通过实体、属性及其关联关系获取结构化数据。

本研究围绕声音资源的生产主体、语言关联及词形与音频关联设计了六组查询。

六组查询代码统一保存在 `query` 文件中，按照 Q1—Q6 编号排列。

### 2.2 查询代码及研究内容

| 编号 | 查询内容 | 研究用途 |
|---|---|---|
| Q1 | 英语相关实体及其声音资源 | 获取指定语言实体关联的声音资源 |
| Q2 | 用户 Liyah26 相关的声音资源 | 考察特定用户参与的声音资源生产活动 |
| Q3 | 相关实体及声音资源的关联数据 | 补充声音资源及其结构化关联信息 |
| Q4 | 录音者与发声者信息不同的声音记录 | 考察录音者与实际发声者之间的关系 |
| Q5 | 20 个指定媒体实体相关的声音资源 | 获取指定实体范围内的声音资源记录 |
| Q6 | Lexeme、Form 与 P443 音频属性之间的关联 | 分析词形实体与音频资源之间的对应关系 |

### 2.3 查询结果文件

每组查询对应一个 JSON 结果文件，文件名与查询编号保持一致。

| 查询代码 | 查询结果 |
|---|---|
| Q1 | `Q1.json` |
| Q2 | `Q2.json` |
| Q3 | `Q3.json` |
| Q4 | `Q4.json` |
| Q5 | `Q5.json` |
| Q6 | `Q6.json` |

各组查询的返回规模如下：

| 查询编号 | 原始返回记录数 |
|---|---:|
| Q1 | 100 |
| Q2 | 100 |
| Q3 | 20 |
| Q4 | 20 |
| Q5 | 20 |
| Q6 | 2154 |

`query_result.csv` 保存查询结果的 CSV 格式数据，供后续数据整理和统计分析使用。

其中，Q6 围绕 Wikidata 中的词汇实体（Lexeme）、词形（Form）及音频属性 P443 展开。查询获得 2154 条原始记录，涉及 1072 个 Lexeme、1072 个 Form 和 1078 个不同的音频 URL。

对 Q6 查询结果进行整理后，得到 1078 组不同的词形—音频关联。其中，1066 个 Form 各关联一个音频 URL，另外 6 个 Form 各关联两个音频 URL。

## 3. Lingua Libre 语言分类数据采集

本部分通过 Wikimedia Commons 分类体系和 API 获取 Lingua Libre 的语言分类及声音资源数量。数据采集分为 ISO 639-3 分类采集和 QID 分类补充采集两个阶段。

### 3.1 第一阶段：ISO 639-3 语言分类采集

**代码文件：`LinguaLibre_language.py`**

该脚本用于采集 Lingua Libre 按 ISO 639-3 语言代码组织的 Commons 分类数据。

脚本以 `Category:Lingua Libre pronunciation by language` 为分类入口，获取其下的语言子分类，并通过 Wikimedia Commons API 查询各分类的文件数量。

主要处理步骤包括：

1. 获取 Lingua Libre 语言分类入口下的子分类。
2. 提取语言代码、语言名称及 Commons 分类名称。
3. 调用 Commons API 获取各分类的文件数量。
4. 记录分类链接、采集时间、分类状态及空分类信息。
5. 将采集结果保存为 CSV 文件。

**生成文件：**

| 文件名 | 内容 |
|---|---|
| `lingua_libre_language_distribution.csv` | ISO 639-3 语言分类及其文件数量 |
| `lingua_libre_failed_categories.csv` | 采集失败的分类记录 |

`lingua_libre_language_distribution.csv` 是后续语言分类整合工作的基础数据集。此前采集结果包含约 380 条记录，其中包括 379 个现行分类和 1 个历史分类。

### 3.2 第二阶段：QID 分类补充采集

**代码文件：`LinguaLibre_qid.py`**

第一阶段主要采集以 ISO 639-3 代码命名的语言分类。为补充其他标识方式下的 Lingua Libre 声音资源，本研究进一步采集以 Wikidata QID 标识的分类。

该脚本用于获取 QID 分类及其对应的资源数量，补充第一阶段的语言分类数据。

主要处理步骤包括：

1. 获取 Commons 中以 QID 标识的 Lingua Libre 分类。
2. 提取分类名称及对应的 Wikidata 实体标识。
3. 通过 Commons API 获取分类文件数量。
4. 整理 QID、分类名称、资源数量及相关链接。
5. 将采集结果保存为 CSV 文件。

**生成文件：**

| 文件名 | 内容 |
|---|---|
| `lingua_libre_qid_categories.csv` | QID 分类及其文件数量 |
| `lingua_libre_language_distribution_complete.csv` | 补充 QID 分类后的语言分类数据 |
| `lingua_libre_qid_failed.csv` | QID 分类采集失败记录 |

数据采集过程中，Wikimedia Commons API 对请求频率实施限制。脚本通过记录请求状态及失败分类，保留采集过程中的数据状态信息。

### 3.3 ISO 分类与 QID 分类的关系

ISO 639-3 代码和 Wikidata QID 是两种不同的分类标识方式。

第一阶段采集以 ISO 639-3 代码标识的语言分类，第二阶段补充采集以 Wikidata QID 标识的分类。两部分数据共同构成 Lingua Libre 语言分类的基础数据。

两类分类数据经过整合后，进入后续的实体识别和人工核查环节。

## 4. Lingua Libre 用户分布数据

**代码文件：`LinguaLibre_user.py`**

该脚本用于采集和整理 Lingua Libre 声音资源相关的 Commons 用户信息，统计不同用户参与声音资源上传活动的分布情况。

主要工作包括：

1. 获取 Lingua Libre 声音资源相关的用户信息。
2. 整理用户与声音文件之间的关联。
3. 统计不同用户对应的声音资源数量。
4. 将用户及其资源分布保存为 CSV 文件。

**生成文件：**

`lingua_libre_user_distribution.csv`

该数据集用于分析 Lingua Libre 声音资源上传者的构成及资源分布情况，为考察声音生产活动的参与主体和集中程度提供数据支持。

## 5. 语言分类数据整理与人工核查

在完成 ISO 639-3 分类采集和 QID 分类补充采集后，本研究进一步整理不同来源的语言分类数据，并对 QID 对应的 Wikidata 实体开展人工核查。

### 5.1 ISO 语言资源数量排序

**文件名：`lingua_libre_iso_language_ranking.csv`**

该文件基于 `lingua_libre_language_distribution.csv` 整理形成，按照 ISO 639-3 语言分类对应的声音文件数量进行排序。

主要用于呈现 Lingua Libre 中不同语言分类的资源规模及其分布情况，为语言资源规模比较提供基础数据。

### 5.2 合并与人工核查数据

**文件名：`lingua_libre_language_distribution_merged_reviewed_v2.csv`**

该文件整合 ISO 639-3 语言分类数据与 QID 分类数据，并加入人工核查结果，形成最终用于语言分布分析的数据集。

数据整理包括以下环节：

1. 汇总 ISO 639-3 语言分类及其文件数量。
2. 合并 QID 分类及其对应的资源数量。
3. 整理语言名称、分类名称、Wikidata 实体标识及分类链接。
4. 对 QID 对应的 Wikidata 实体进行人工核查。
5. 记录分类有效性、核查状态及相关说明。
6. 根据核查结果区分现行语言分类、非语言实体及历史分类。

人工核查主要依据 Wikidata 实体信息及其实际指向的知识对象开展。例如，Q1616056 对应的 Hestia Tapestry 实际上是拜占庭时期的挂毯，并非语言实体。因此，该分类保留在原始分类记录中，其文件数量不计入语言资源规模统计。

数据集中的核查状态包括：

| 状态 | 含义 |
|---|---|
| `valid` | 经核查确认属于语言实体 |
| `invalid` | 经核查确认不属于语言实体 |
| `pending` | 尚待进一步核查 |
| `historical` | 历史分类 |

最终数据集保留分类原始信息、资源数量及人工核查记录，为分析 Lingua Libre 的语言资源分布和分类结构提供依据。

## 6. 文件清单与对应关系

本仓库文件按照数据采集和处理环节整理如下。

### 6.1 SPARQL 查询文件

| 文件名 | 文件类型 | 用途 |
|---|---|---|
| `query` | SPARQL | 保存 Q1—Q6 六组查询代码 |
| `Q1.json` | JSON | Q1 查询结果 |
| `Q2.json` | JSON | Q2 查询结果 |
| `Q3.json` | JSON | Q3 查询结果 |
| `Q4.json` | JSON | Q4 查询结果 |
| `Q5.json` | JSON | Q5 查询结果 |
| `Q6.json` | JSON | Q6 查询结果 |
| `query_result.csv` | CSV | 查询结果的表格化数据 |

### 6.2 Python 脚本及其生成文件

| 代码文件 | 生成的数据文件 | 用途 |
|---|---|---|
| `LinguaLibre_language.py` | `lingua_libre_language_distribution.csv` | ISO 639-3 语言分类采集 |
| `LinguaLibre_language.py` | `lingua_libre_failed_categories.csv` | ISO 分类采集失败记录 |
| `LinguaLibre_qid.py` | `lingua_libre_qid_categories.csv` | QID 分类补充采集 |
| `LinguaLibre_qid.py` | `lingua_libre_language_distribution_complete.csv` | 补充 QID 分类后的数据 |
| `LinguaLibre_qid.py` | `lingua_libre_qid_failed.csv` | QID 分类采集失败记录 |
| `LinguaLibre_user.py` | `lingua_libre_user_distribution.csv` | 用户分布统计 |

### 6.3 整理后的数据文件

| 文件名 | 数据来源 | 用途 |
|---|---|---|
| `lingua_libre_iso_language_ranking.csv` | `lingua_libre_language_distribution.csv` | ISO 语言分类资源数量排序 |
| `lingua_libre_language_distribution_merged_reviewed_v2.csv` | ISO 分类数据与 QID 分类数据 | 合并及人工核查后的语言分布数据 |

## 7. 数据来源与处理说明

### 7.1 数据来源

本仓库数据主要来自以下平台：

- **Wikimedia Commons**：提供 Lingua Libre 声音文件、分类信息、文件上传记录及用户信息。
- **Wikidata**：提供语言实体、词汇实体、词形及相关属性的结构化数据。
- **Wikidata Query Service**：提供 SPARQL 查询服务，用于获取实体及其关联数据。

### 7.2 数据采集与整理

本研究通过 SPARQL 查询和 Wikimedia Commons API 获取结构化数据，并使用 Python 完成分类信息采集、用户分布整理和数据输出。

语言分类数据经过 ISO 分类采集、QID 分类补充、数据合并和人工核查等环节。相关 CSV 文件保留了不同阶段的数据记录，为论文中的语言资源规模分析提供可追溯的数据基础。

### 7.3 数据更新

Wikimedia Commons 和 Wikidata 的分类、文件及实体信息持续更新。本仓库保存的是研究数据采集时点形成的数据记录。重新执行查询或采集脚本时，所得结果将随平台数据变化而更新。

## 8. 电子附录的使用

本仓库中的 SPARQL 查询代码、Python 脚本及 CSV、JSON 数据文件共同构成论文实证研究的电子附录。

读者可以通过 `query` 文件查看六组 SPARQL 查询，通过对应 JSON 文件查看查询返回结果，通过三个 Python 脚本了解 Lingua Libre 分类和用户数据的采集过程，并结合相关 CSV 文件追踪原始数据、分类补充数据及人工核查数据之间的关系。

本仓库旨在完整呈现论文相关数据的获取、整理与分析过程。
