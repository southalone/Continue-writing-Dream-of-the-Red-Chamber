import json
import os
import re
from typing import List

from openai import OpenAI


"""
一键串联脚本（单文件版本）：
1. 直接用云雾 Yunwu 的 chat.completions 接口为每个模型生成后 40 回大纲（dagang_模型名.json）
2. 再用同一接口，遍历模型列表 MODEL_LIST，根据对应的大纲文件续写正文

说明：
- 不再调用外部的 dagang.py / xuxie.py / extract_json.py，所有逻辑都写在本文件中。
- 调模型使用的是你刚才的 Yunwu OpenAI 兼容接口（chat.completions）方案。
- 每个模型都有独立的大纲文件，不再生成通用的 dagang.json 和 dagang_extracted.json。
"""


# ==== 需要你自行填写 / 修改的配置 ====

# 云雾平台 API Key（替换为你自己的）
YUNWU_API_KEY = "xxxx"

# 云雾 OpenAI 兼容接口地址
YUNWU_BASE_URL = "https://yunwu.ai/v1"

# 初始化 OpenAI 客户端
client = OpenAI(
    base_url=YUNWU_BASE_URL,
    api_key=YUNWU_API_KEY
)

# 需要用于续写的模型列表（你可以在这里添加 / 删除模型名称）
MODEL_LIST: List[str] = [
    #"gpt-5",
    #"kimi-k2",
    #"doubao-seed-1-6-251015",
    #"claude-haiku-4-5-20251001",
    #"ERNIE-3.5-8K",
    #"meta-llama/llama-4-scout",
    #"grok-4.1",
    #"gemini-3-pro-preview",
    #"meta-llama/llama-4-maverick",
]

# 单次请求失败后的重试次数（指数退避）
MAX_API_RETRIES = 5

# 每一回整体生成的最大尝试次数
CHAPTER_MAX_ATTEMPTS = 5



# ==== 第一部分：通用 Yunwu Chat 调用 ====

SYSTEM_INSTRUCTION = """
扮演一位熟知清代古典小说艺术和叙事风格的专业文学作家。

文风要求：必须模仿曹雪芹《红楼梦》的笔法：语言典雅、叙事细腻、节奏舒缓、情感含蓄、细节丰富。不得使用现代化语言。
修辞要求：善用诗词、谶语、比喻、典故，保持人物对话的各自特色。
结构要求：保持章回体小说的传统结构，回目使用双句对仗格式，正文自然展开叙事。
长度要求：**每回正文必须不少于5000字，建议在5000-10000字之间**。重在情景细节的描摹，包括环境描写、人物动作、心理活动、对话细节等。如果生成的内容少于5000字，将被视为不合格，必须重新生成。请务必在第一次生成时就达到5000字以上的要求。
"""
INITIAL_CONTEXT = (
    "第80回中，贾府上下正紧锣密鼓准备'冲喜'大婚。黛玉病情恶化，但仍被蒙在鼓里。"
    "宝玉通灵宝玉丢失，心神大乱，正在卧病。王熙凤与王夫人已秘密落实掉包计。"
)


def call_yunwu_chat(model: str, system_prompt: str, user_prompt: str) -> str:
    """
    用 Yunwu OpenAI 兼容接口发起一次 chat.completions 调用，带简单重试。
    """
    for attempt in range(MAX_API_RETRIES):
        try:
            response = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.7,
                max_tokens=25000,
            )
            return response.choices[0].message.content
        except Exception as e:
            print(f"  调用 Yunwu API 失败（第 {attempt + 1}/{MAX_API_RETRIES} 次）：{e}")
            if attempt == MAX_API_RETRIES - 1:
                raise

    raise RuntimeError("Yunwu API 调用失败（达到最大重试次数）")


# ==== 第二部分：大纲生成逻辑（改写自 dagang.py） ====

OUTLINE_SYSTEM_INSTRUCTION = """
一、身份设定
1. 专业背景：精通《红楼梦》研究的文学博士
2. 创作资历：有20年古典小说创作经验
3. 艺术追求：致力于还原曹雪芹"字字看来皆是血"的创作精神
4. 任务目标：为《红楼梦》后40回（第81-120回）创作详细的大纲

二、大纲要求
1. 每回需包含：回目（双句对仗）、核心情节、主要人物、关键事件
2. 确保情节连贯，符合前80回的人物性格和故事走向
3. 体现《红楼梦》的悲剧主题和"白茫茫大地真干净"的结局
4. 大纲要详细但简洁，便于后续创作参考
"""

OUTLINE_REQUIREMENT = """
请为《红楼梦》后40回（第81-120回）生成符合原著叙事特色的大纲，用于指导AI续写。

每回大纲包含（JSON 结构示例）：

{
    "chapter_number": 回数,
    "title": "对仗回目（7-8字双句）",
    
    "narrative_characteristics": {
        "叙事主线": "本回主要推进的故事线索（如：宝黛情感、家族衰败、个人命运等）",
        "叙事风格": "本回主要叙事手法（如：日常琐事见真章、戏剧冲突、心理描写为主等）",
        "时间跨度": "本回故事时间范围（如：一日内、数日、跨越季节等）"
    },
    
    "scene_transitions": [
        {
            "场景": "地点（如：潇湘馆）",
            "在场人物": ["人物1", "人物2"],
            "核心内容": "该场景发生的主要事件和对话",
            "叙事功能": "推进情节/刻画人物/埋设伏笔/渲染氛围"
        }
    ],
    
    "key_plot_points": [
        "本回重要的情节转折或发展节点",
        "按时间顺序排列，突出关键性而非结构性"
    ],
    
    "character_development": {
        "主要人物": "本回中该人物的表现、心理变化或命运转折",
        "注意保持人物性格的前后一致性"
    },
    
    "literary_elements": {
        "诗词意象": "出现的诗词、意象或象征",
        "细节描写": "重要的细节描写（如：服饰、环境、动作等）",
        "伏笔线索": "为后续情节埋下的伏笔"
    },
    
    "narrative_flow": "本回叙事节奏说明（如：舒缓的日常描写中突转急下/层层递进的矛盾冲突等）"
}
"""

CHAPTER_81_EXAMPLE = {
    "chapter_number": 81,
    "title": "惜春悟静辞繁宇　宝玉伤玉入梦魂",
    "narrative_characteristics": {
        "叙事主线": "家族衰败与个人命运并行，惜春出家与宝玉失玉互为映照",
        "叙事风格": "以静写动，日常细节中见人物心理波澜",
        "时间跨度": "两日内",
    },
    "scene_transitions": [
        {
            "场景": "紫鹃房",
            "在场人物": ["惜春", "紫鹃"],
            "核心内容": "惜春倾诉出家决意，紫鹃以姐妹旧情劝止仍无效",
            "叙事功能": "刻画人物/埋设伏笔",
        },
        {
            "场景": "贾母正室",
            "在场人物": ["贾母", "王夫人", "惜春"],
            "核心内容": "惜春当众请辞尘缘，贾母悲怆准允，王夫人暗怀忧虑",
            "叙事功能": "推进情节/渲染氛围",
        },
        {
            "场景": "潇湘馆外回廊",
            "在场人物": ["宝玉", "湘云"],
            "核心内容": "宝玉因通灵宝玉未复得而恍惚，湘云以诗义宽慰",
            "叙事功能": "刻画人物/埋设伏笔",
        },
    ],
    "key_plot_points": [
        "惜春彻悟红尘，正式启程前往栊翠庵",
        "贾母为惜春操办清修仪礼，暗喻家族香火断绝",
        "宝玉失玉成痴，幻听黛玉旧曲，病势更沉",
    ],
    "character_development": {
        "惜春": "由冷眼旁观转为主动求清静，决绝中带慈悲，昭示贾府散乱",
        "宝玉": "失玉后情绪浮沉，逐步游离俗世，预示痴梦之路",
        "贾母": "悲中含忍，象征旧贵族对命运无力的哀号",
    },
    "literary_elements": {
        "诗词意象": "湘云以'冷月敲窗'句寄托惜春清修意，宝玉梦回潇湘旧词",
        "细节描写": "惜春换素衣、剪云鬓，宝玉抚残玉囊的动作强化心境",
        "伏笔线索": "提及贾府财力不支，暗示后续抄检与败落",
    },
    "narrative_flow": "表面平缓的家常对话中暗伏诀别，末尾以宝玉幻梦骤然收束",
   # "故事梗概": "本回以惜春出家与宝玉失玉两条线索并行展开。惜春在紫鹃房中倾诉出家决意，紫鹃以姐妹旧情劝止仍无效。随后惜春在贾母正室当众请辞尘缘，贾母悲怆准允，王夫人暗怀忧虑。与此同时，宝玉因通灵宝玉未复得而恍惚，在潇湘馆外回廊中，湘云以诗义宽慰。惜春彻悟红尘，正式启程前往栊翠庵，贾母为惜春操办清修仪礼，暗喻家族香火断绝。宝玉失玉成痴，幻听黛玉旧曲，病势更沉。本回通过惜春的决绝与宝玉的恍惚，展现了家族衰败与个人命运的交织，以表面平缓的家常对话中暗伏诀别，末尾以宝玉幻梦骤然收束，为后续情节埋下伏笔。",
}


def extract_json_from_text(text: str) -> str:
    """
    从文本中提取 JSON 内容，处理 markdown 代码块等情况。
    使用括号匹配来找到完整的 JSON 数组。
    """
    # 移除首尾空白
    text = text.strip()
    
    # 尝试匹配 markdown 代码块中的 JSON
    json_block_pattern = r'```(?:json)?\s*(\[.*?\])\s*```'
    match = re.search(json_block_pattern, text, re.DOTALL)
    if match:
        json_candidate = match.group(1)
        # 验证提取的内容是否是有效的 JSON
        try:
            json.loads(json_candidate)
            return json_candidate
        except json.JSONDecodeError:
            pass  # 继续尝试其他方法
    
    # 尝试直接找到 JSON 数组（使用括号匹配）
    start_idx = text.find('[')
    if start_idx == -1:
        raise ValueError("未找到 JSON 数组起始标记 '['")
    
    # 使用括号匹配找到完整的数组
    bracket_count = 0
    end_idx = -1
    for i in range(start_idx, len(text)):
        if text[i] == '[':
            bracket_count += 1
        elif text[i] == ']':
            bracket_count -= 1
            if bracket_count == 0:
                end_idx = i
                break
    
    if end_idx == -1 or end_idx <= start_idx:
        raise ValueError("未找到完整的 JSON 数组（括号不匹配）")
    
    # 提取 JSON 部分
    json_text = text[start_idx:end_idx + 1]
    return json_text


def generate_outline_with_yunwu(model: str) -> list:
    """
    用 Yunwu 模型生成 81-120 回大纲，返回列表，并保存到：
    - dagang_模型名.json
    """
    example_json_str = json.dumps(CHAPTER_81_EXAMPLE, ensure_ascii=False, indent=2)

    user_prompt = f"""请严格按照以下要求生成《红楼梦》后40回（第81-120回）的详细大纲：


**大纲生成要求：**
{OUTLINE_REQUIREMENT}

**第81回示例（JSON格式参考）：**
{example_json_str}

**输出格式要求：**
1. 必须输出JSON格式，包含一个数组，数组中有40个对象，对应第81-120回
2. 每个对象必须严格包含示例中的字段与结构，所有嵌套字段不可缺省
3. "title"需为7-8字双句对仗，两个句子用全角空格分隔
4. "scene_transitions"至少包含3个场景条目，人物名单使用JSON数组
5. "character_development"需以人物姓名为键，描述其心境或命运变化
6. 保持情节连贯，风格贴合《红楼梦》哀艳沉郁的基调
7. 严禁输出示例以外的额外字段，确保JSON语法有效

请只输出 JSON 数组本身，不要添加任何解释性文字。
"""

    print(f">>> 正在调用 Yunwu 模型 {model} 生成后 40 回大纲（81-120 回）...")
    outline_text = call_yunwu_chat(
        model=model,
        system_prompt=OUTLINE_SYSTEM_INSTRUCTION,
        user_prompt=user_prompt,
    )

    # 尝试提取并解析 JSON
    try:
        # 首先尝试直接解析
        outline = json.loads(outline_text)
    except json.JSONDecodeError:
        # 如果直接解析失败，尝试提取 JSON 内容
        try:
            print(">>> 直接解析失败，尝试从文本中提取 JSON...")
            json_text = extract_json_from_text(outline_text)
            outline = json.loads(json_text)
            print(">>> JSON 提取成功")
        except (json.JSONDecodeError, ValueError) as e:
            # 保存原始输出以便调试
            debug_file = f"debug_outline_output_{re.sub(r'[<>:\"/\\|?*\s]', '_', model)}.txt"
            with open(debug_file, "w", encoding="utf-8") as f:
                f.write(outline_text)
            raise RuntimeError(
                f"生成的大纲不是合法 JSON，请检查模型输出。\n"
                f"错误：{e}\n"
                f"输出内容已保存到：{debug_file}\n"
                f"输出内容开头：{outline_text[:1000]}"
            )

    # 保存到 dagang_模型名.json
    model_safe = re.sub(r'[<>:"/\\|?*\s]', '_', model)
    dagang_model_path = f"dagang_{model_safe}.json"
    with open(dagang_model_path, "w", encoding="utf-8") as f:
        json.dump(outline, f, ensure_ascii=False, indent=2)

    print(f">>> 大纲已保存到 {dagang_model_path}")
    return outline


def load_outline(path: str):
    if not os.path.exists(path):
        raise FileNotFoundError(f"未找到大纲文件：{path}，请先运行大纲生成步骤。")
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def generate_story_summary_for_chapter(model: str, chapter_info: dict) -> str:
    """
    为单回生成故事梗概（不少于300字）
    """
    chapter_number = chapter_info.get("chapter_number", 0)
    title = chapter_info.get("title", "")
    
    # 构建生成故事梗概的prompt
    system_prompt = "你是一位熟悉《红楼梦》的文学评论家，擅长撰写章节故事梗概。"
    
    user_prompt = f"""请为《红楼梦》第{chapter_number}回"{title}"撰写一篇详细的故事梗概。

**本回大纲信息：**
- 回目：{title}
- 叙事特征：{json.dumps(chapter_info.get('narrative_characteristics', {}), ensure_ascii=False)}
- 关键情节：{json.dumps(chapter_info.get('key_plot_points', []), ensure_ascii=False)}
- 人物发展：{json.dumps(chapter_info.get('character_development', {}), ensure_ascii=False)}
- 场景转换：{json.dumps(chapter_info.get('scene_transitions', []), ensure_ascii=False)}

**要求：**
1. 故事梗概需完整概括本回的主要情节、人物发展和关键事件
2. 字数不少于300字
3. 语言流畅，符合《红楼梦》的叙事风格
4. 需包含本回的核心冲突、人物心理变化和情节推进

请直接输出故事梗概，不要添加其他说明文字。"""
    
    summary = call_yunwu_chat(model=model, system_prompt=system_prompt, user_prompt=user_prompt)
    return summary.strip()


def add_story_summaries_to_outline(outline: list, model: str = None) -> list:
    """
    为大纲中的每一回添加故事梗概（如果还没有的话）
    """
    if model is None:
        if not MODEL_LIST:
            raise ValueError("MODEL_LIST 不能为空，请至少添加一个模型名称")
        model = MODEL_LIST[0]
    
    updated_outline = []
    total_chapters = len(outline)
    
    print(f">>> 开始为 {total_chapters} 回大纲添加故事梗概...")
    
    for idx, chapter_info in enumerate(outline):
        chapter_number = chapter_info.get("chapter_number", idx + 81)
        title = chapter_info.get("title", "")
        
        # 检查是否已有故事梗概
        if "故事梗概" in chapter_info and chapter_info["故事梗概"] and len(chapter_info["故事梗概"]) >= 300:
            print(f"  第 {chapter_number} 回已有故事梗概，跳过")
            updated_outline.append(chapter_info)
            continue
        
        print(f"  正在为第 {chapter_number} 回生成故事梗概（进度 {idx + 1}/{total_chapters}）...")
        try:
            story_summary = generate_story_summary_for_chapter(model, chapter_info)
            
            # 如果生成的故事梗概少于300字，重新生成
            if len(story_summary) < 300:
                print(f"    故事梗概字数不足（{len(story_summary)}字），重新生成...")
                story_summary = generate_story_summary_for_chapter(model, chapter_info)
            
            chapter_info["故事梗概"] = story_summary
            print(f"    ✓ 第 {chapter_number} 回故事梗概生成完成（{len(story_summary)}字）")
        except Exception as e:
            print(f"    ✗ 第 {chapter_number} 回故事梗概生成失败：{e}")
            # 如果生成失败，至少添加一个占位符
            chapter_info["故事梗概"] = f"第{chapter_number}回{title}的故事梗概生成失败，请手动补充。"
        
        updated_outline.append(chapter_info)
    
    print(f">>> 故事梗概添加完成")
    return updated_outline


# ==== 第三部分：调用 Yunwu 模型进行续写（改写自 xuxie.py 的逻辑） ====


def build_chapter_prompt(context_summary: str, chapter_info: dict) -> str:
    """
    按你现在 dagang_extracted.json 的结构，构造续写提示词。
    """
    chapter_number = chapter_info["chapter_number"]
    title = chapter_info["title"]

    # 叙事特征
    nc = chapter_info.get("narrative_characteristics", {})
    nc_text_lines = [f"- {k}：{v}" for k, v in nc.items()]
    narrative_characteristics_text = "\n".join(nc_text_lines) if nc_text_lines else "（无特别说明）"

    # 场景切换
    st_list = chapter_info.get("scene_transitions", [])
    scene_lines = []
    for i, scene in enumerate(st_list, 1):
        scene_lines.append(
            f"  {i}. 场景：{scene.get('场景', '')}\n"
            f"     在场人物：{'、'.join(scene.get('在场人物', []))}\n"
            f"     核心内容：{scene.get('核心内容', '')}\n"
            f"     叙事功能：{scene.get('叙事功能', '')}"
        )
    scene_transitions_text = "\n".join(scene_lines) if scene_lines else "（无场景拆分，按整体叙事）"

    # 关键情节
    kps = chapter_info.get("key_plot_points", [])
    key_plot_points_text = "\n".join([f"  {i+1}. {pt}" for i, pt in enumerate(kps)]) or "  （作者自拟，但需吻合整回主旨）"

    # 人物发展
    cd = chapter_info.get("character_development", {})
    cd_lines = [f"- {role}：{desc}" for role, desc in cd.items()]
    character_development_text = "\n".join(cd_lines) if cd_lines else "（人物心理与命运由作者据前后文自洽发挥）"

    # 文学元素
    le = chapter_info.get("literary_elements", {})
    le_lines = [f"- {k}：{v}" for k, v in le.items()]
    literary_elements_text = "\n".join(le_lines) if le_lines else "（比兴、诗词、伏笔由作者自由发挥，但须符合红楼梦格调）"

    # 叙事节奏
    narrative_flow = chapter_info.get("narrative_flow", "（整体叙事节奏由作者掌握，但须沉稳细腻、与前后回衔接自然。）")

    user_query = f"""请严格按照以下要求创作第{chapter_number}回续写：

**上一回情节总结（上下文记忆）：**
{context_summary}

**本回回目：**
第{chapter_number}回：{title}

**本回叙事特征：**
{narrative_characteristics_text}

**本回场景切换与段落安排：**
{scene_transitions_text}

**本回关键情节要点：**
{key_plot_points_text}

**主要人物的性格与命运走向（请严格遵守）：**
{character_development_text}

**建议采用的诗词、意象与伏笔元素：**
{literary_elements_text}

**整体叙事节奏与氛围：**
{narrative_flow}

请在创作时：
- 不得违背上述大纲中的人物走向与关键情节；
- 可以根据需要细化日常生活细节、对话与心理活动；
- 如需补充情节，必须与大纲精神一致，并为后续回目预留空间。

**重要字数要求：**
- 本回正文必须达到**至少5000字**，建议在5000-10000字之间。
- 请通过丰富的细节描写、人物对话、心理活动、环境描写、动作描写等方式来充实内容。
- 不要为了凑字数而重复内容，而是要通过细腻的叙事和丰富的细节来自然达到字数要求。
- 如果生成的内容少于5000字，将被视为不合格。

请确保你的回复只包含小说正文，严格遵守系统指令中的文风要求和结构要求（以"第{chapter_number}回：{title}"开始，以诗词或韵语结尾）。"""
    return user_query


def summarize_for_next_context(model: str, chapter_text: str, chapter_number: int, title: str, max_length: int = 1000) -> str:
    """
    用 Yunwu 模型做一个简短摘要，作为下一回的 context_summary。
    """
    system_prompt = (
        "你是一名熟悉《红楼梦》情节线索的文学编辑，负责用简洁严肃的文风总结每一回的主要情节。"
    )
    user_prompt = f"""【章节信息】第{chapter_number}回：{title}

请用不超过 {max_length} 字的中文，对下文这回正文做概要性总结。
要求：
- 交代清楚本回的时间推进、主要冲突、关键情节和人物命运走向；
- 不要加入对后续情节的预测或评论；
- 文风可平实一点，无需模仿原文句式。

【本回正文节选】
{chapter_text}
"""
    summary = call_yunwu_chat(model=model, system_prompt=system_prompt, user_prompt=user_prompt)
    if len(summary) > max_length:
        summary = summary[:max_length] + "…"
    return summary.strip()


def generate_novel_for_model(model: str, outline: list):
    """
    使用指定模型，根据大纲 outline 生成 81-120 回正文，输出到独立目录。
    """
    output_dir = f"续写内容_{model}"
    os.makedirs(output_dir, exist_ok=True)

    context_summary = INITIAL_CONTEXT
    all_chapters = []

    print(f"\n====== 使用模型：{model} 开始续写 ======")

    for idx, chapter_info in enumerate(outline):
        chapter_number = chapter_info["chapter_number"]
        title = chapter_info["title"]

        print(f"\n正在续写第 {chapter_number} 回：{title} （进度 {idx + 1}/{len(outline)}）")

        chapter_text = None
        success = False

        for attempt in range(1, CHAPTER_MAX_ATTEMPTS + 1):
            print(f"  尝试生成本回（第 {attempt}/{CHAPTER_MAX_ATTEMPTS} 次）...")
            try:
                user_prompt = build_chapter_prompt(context_summary, chapter_info)
                chapter_text = call_yunwu_chat(model=model, system_prompt=SYSTEM_INSTRUCTION, user_prompt=user_prompt)
                
                # 检查字数，如果少于5000字，重新生成
                if len(chapter_text) < 5000:
                    print(f"  当前字数：{len(chapter_text)} 字，不足5000字，重新生成...")
                    rewrite_prompt = user_prompt + f"""

**参考已生成内容（请基于此重新创作，确保达到5000字以上）：**
{chapter_text}

请根据上述已生成的内容和原始要求，重新创作一篇完整的第{chapter_number}回正文，确保字数达到5000字以上。请保持情节连贯、风格一致，可以适当扩展细节描写和对话内容。"""
                    chapter_text = call_yunwu_chat(model=model, system_prompt=SYSTEM_INSTRUCTION, user_prompt=rewrite_prompt)
                    print(f"  重新生成后字数：{len(chapter_text)} 字")
                
                success = True
                break
            except Exception as e:
                print(f"  第 {attempt} 次生成失败：{e}")

        if not success or not chapter_text:
            print(f"✗ 第 {chapter_number} 回续写失败，跳过本回。")
            context_summary = f"第{chapter_number}回续写失败，请参考大纲继续。"
            continue

        # 保存单回内容
        # 清理文件名中的非法字符（Windows 不允许的字符：< > : " / \ | ? *）
        chapter_filename_safe = re.sub(r'[<>:"/\\|?*\s]', '_', title)
        chapter_file = os.path.join(output_dir, f"第{chapter_number}回_{chapter_filename_safe}.txt")
        with open(chapter_file, "w", encoding="utf-8") as f:
            f.write(chapter_text)

        all_chapters.append(
            {
                "chapter_number": chapter_number,
                "title": title,
                "content": chapter_text,
            }
        )

        # 生成下一回摘要
        try:
            context_summary = summarize_for_next_context(model=model, chapter_text=chapter_text, chapter_number=chapter_number, title=title)
        except Exception as e:
            print(f"  摘要生成失败，改用截断正文作为上下文：{e}")
            context_summary = chapter_text[:1000] + "…" if len(chapter_text) > 1000 else chapter_text

        print(f"✓ 第 {chapter_number} 回续写完成，已保存到 {chapter_file}")

    # 保存全部续写
    all_json_path = os.path.join(output_dir, "全部续写内容.json")
    with open(all_json_path, "w", encoding="utf-8") as f:
        json.dump(all_chapters, f, ensure_ascii=False, indent=2)

    all_txt_path = os.path.join(output_dir, "全部续写内容.txt")
    with open(all_txt_path, "w", encoding="utf-8") as f:
        for ch in all_chapters:
            f.write("\n" + "=" * 60 + "\n")
            f.write(f"第{ch['chapter_number']}回：{ch['title']}\n")
            f.write("=" * 60 + "\n\n")
            f.write(ch["content"])
            f.write("\n\n")

    print(f"\n====== 模型 {model} 续写完成，共生成 {len(all_chapters)} 回 ======")
    print(f"JSON 汇总：{all_json_path}")
    print(f"TXT 汇总：{all_txt_path}")


def main():
    if not MODEL_LIST:
        raise ValueError("MODEL_LIST 不能为空，请至少添加一个模型名称")

    # 为每个模型分别生成大纲并续写
    for model in MODEL_LIST:
        # 清理模型名中的非法字符（Windows 不允许的字符：< > : " / \ | ? *）
        model_safe = re.sub(r'[<>:"/\\|?*\s]', '_', model)
        dagang_model_path = f"dagang_{model_safe}.json"
        
        # 1. 如果本地不存在该模型的大纲，则用 Yunwu 模型生成一份；否则直接读取已有大纲
        if os.path.exists(dagang_model_path):
            outline = load_outline(dagang_model_path)
            print(f">>> 已加载现有大纲（从 {dagang_model_path}），共 {len(outline)} 回")
        else:
            outline = generate_outline_with_yunwu(model)

        # 2. 检查并添加故事梗概（如果缺少或不足300字）
        outline = add_story_summaries_to_outline(outline, model=model)
        
        # 3. 保存更新后的大纲到 dagang_模型名.json
        with open(dagang_model_path, "w", encoding="utf-8") as f:
            json.dump(outline, f, ensure_ascii=False, indent=2)
        print(f">>> 已保存更新后的大纲到 {dagang_model_path}")

        # 4. 使用该模型的大纲进行续写
        print(f">>> 已加载大纲，共 {len(outline)} 回")
        generate_novel_for_model(model, outline)


if __name__ == "__main__":
    main()


