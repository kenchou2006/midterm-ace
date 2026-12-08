import sys
import os
import re
import json

try:
    import pymupdf as fitz
except ImportError:
    try:
        import fitz
    except ImportError:
        meta_path = os.path.join('public', 'data', 'exams_meta.json')
        data_path = os.path.join('public', 'data', 'net_mgmt.json')
        py_data_path = os.path.join('public', 'data', 'adv_python.json')
        if os.path.exists(meta_path) and os.path.exists(data_path) and os.path.exists(py_data_path):
            print("[Notice] Missing Python dependency: pymupdf")
            print("[Notice] Using existing pre-compiled question banks in public/data/. Skipping re-extraction.")
            sys.exit(0)
        else:
            print("[Error] Missing required Python package: pymupdf", file=sys.stderr)
            print("Please install it with: pip install -r requirements.txt", file=sys.stderr)
            sys.exit(1)

RAW_DIR = '題庫原檔'
PDF_FILENAME = '網路管理實務-1110112.pdf'

SECTION_DEFS = {
    1: '第一部分：網路架構、OSI 模型與傳輸媒體',
    2: '第二部分：IP 位址、子網路遮罩與路由技術',
    3: '第三部分：網路設備、無線網路與應用服務',
    4: '第四部分：網路安全、加解密與防火牆防護',
    5: '第五部分：網路故障排除、SNMP 管理與維運實務',
}


def smart_join(prev_text: str, next_text: str) -> str:
    """Join wrapped PDF lines without inserting unwanted spaces inside Chinese text."""
    if not prev_text:
        return next_text
    if not next_text:
        return prev_text
    if re.match(r'^.*[A-Za-z0-9]$', prev_text) and re.match(r'^[A-Za-z0-9].*$', next_text):
        return f"{prev_text} {next_text}"
    return f"{prev_text}{next_text}"


def extract_network_management():
    pdf_path = os.path.join(RAW_DIR, PDF_FILENAME)
    if not os.path.exists(pdf_path):
        raise FileNotFoundError(f"Source PDF not found: {pdf_path}")

    print(f"--- Processing {PDF_FILENAME} ---")
    doc = fitz.open(pdf_path)

    lines = []
    for pno, page in enumerate(doc):
        page_dict = page.get_text('dict')
        for block in page_dict.get('blocks', []):
            if block.get('type') != 0:
                continue
            for line in block.get('lines', []):
                spans = line.get('spans', [])
                txt = ''.join(s.get('text', '') for s in spans).strip()
                if not txt:
                    continue
                has_red = any(s.get('color', 0) != 0 and s.get('text', '').strip() for s in spans)
                lines.append({
                    'page': pno + 1,
                    'text': txt,
                    'red': has_red,
                })

    raw_questions = []
    curr = None
    curr_opt = None
    part = 1
    prev_num = 0

    for l in lines:
        txt = l['text']
        m_q = re.match(r'^(\d+)\.(.*)', txt)
        if m_q and not re.match(r'^\d+\.\d+\.\d+\.\d+', txt):
            num = int(m_q.group(1))
            rest = m_q.group(2).strip()
            if num == 1 and prev_num > 10:
                part += 1
            if curr is not None:
                raw_questions.append(curr)
            curr = {
                'part': part,
                'num': num,
                'page': l['page'],
                'stem': rest,
                'options': [],
                'answers': [],
            }
            curr_opt = None
            prev_num = num
            continue

        m_opt = re.match(r'^\(([A-E])\)\s*(.*)', txt)
        if m_opt and curr is not None:
            key = m_opt.group(1)
            otext = m_opt.group(2).strip()
            curr_opt = {'key': key, 'text': otext}
            curr['options'].append(curr_opt)
            if l['red'] and key not in curr['answers']:
                curr['answers'].append(key)
            continue

        if curr is not None:
            if curr_opt is not None:
                curr_opt['text'] = smart_join(curr_opt['text'], txt)
                if l['red'] and curr_opt['key'] not in curr['answers']:
                    curr['answers'].append(curr_opt['key'])
            else:
                curr['stem'] = smart_join(curr['stem'], txt)

    if curr is not None:
        raw_questions.append(curr)

    # Deduplicate exact duplicate question stems within the same part (e.g. PDF page 21 Q45 duplicate)
    questions = []
    seen_in_part = set()
    global_index = 0

    for q in raw_questions:
        dedup_key = (q['part'], q['stem'])
        if dedup_key in seen_in_part:
            print(f"[Notice] Skipping duplicate question in Part {q['part']} Q{q['num']}: {q['stem'][:40]}...")
            continue
        seen_in_part.add(dedup_key)

        if not q['answers']:
            raise ValueError(f"Missing answer in Part {q['part']} Q{q['num']} (page {q['page']})")
        if len(q['options']) < 2:
            raise ValueError(f"Insufficient options in Part {q['part']} Q{q['num']} (page {q['page']})")

        global_index += 1
        ans_str = ''.join(sorted(q['answers']))
        is_multi = len(ans_str) > 1
        sec_id = q['part']
        sec_name = SECTION_DEFS.get(sec_id, f'第 {sec_id} 部分')

        questions.append({
            'id': f'net_mgmt_{sec_id}_{global_index}',
            'globalIndex': global_index,
            'examId': 'net_mgmt',
            'section': sec_id,
            'sectionName': sec_name,
            'number': global_index,
            'type': 'multiple' if is_multi else 'single',
            'typeLabel': '複選題' if is_multi else '單選題',
            'question': q['stem'],
            'options': q['options'],
            'answer': ans_str,
            'images': [],
            'page': q['page'],
        })

    return questions


def main():
    os.makedirs(os.path.join('public', 'data'), exist_ok=True)
    questions = extract_network_management()
    print(f"Extracted total: {len(questions)} questions.")

    with open(os.path.join('public', 'data', 'net_mgmt.json'), 'w', encoding='utf-8') as f:
        json.dump(questions, f, ensure_ascii=False, indent=2)

    sections_meta = []
    for sec_id, sec_name in SECTION_DEFS.items():
        count = len([q for q in questions if q['section'] == sec_id])
        sections_meta.append({
            'id': sec_id,
            'name': f'{sec_name} ({count}題)',
            'count': count,
        })

    exams_meta = [
        {
            'id': 'net_mgmt',
            'title': '網路管理實務',
            'subTitle': f'1110112 完整題庫 (共 {len(questions)} 題)',
            'description': '完整收錄「網路管理實務-1110112」全五大單元單選與複選題庫，涵蓋 OSI 模型與傳輸媒體、IP 位址與子網路遮罩、網路設備與無線應用、網路安全與防火牆、SNMP 管理與故障排除實務。',
            'badge': '網路管理實務',
            'color': 'cyan',
            'totalQuestions': len(questions),
            'sections': sections_meta,
            'defaultTimeMinutes': 60,
            'passRate': 70,
        }
    ]

    adv_python_path = os.path.join('public', 'data', 'adv_python.json')
    if os.path.exists(adv_python_path):
        with open(adv_python_path, 'r', encoding='utf-8') as f:
            py_questions = json.load(f)
        py_sec_defs = {
            1: '第一份練習卷',
            2: '第二份練習卷',
        }
        py_sections_meta = []
        for sec_id, sec_name in py_sec_defs.items():
            count = len([q for q in py_questions if q.get('section') == sec_id])
            py_sections_meta.append({
                'id': sec_id,
                'name': f'{sec_name} ({count}題)',
                'count': count,
            })
        exams_meta.append({
            'id': 'adv_python',
            'title': '進階Python程式設計',
            'subTitle': f'第一、二份練習卷完整題庫 (共 {len(py_questions)} 題)',
            'description': '完整收錄「進階Python程式設計」第一份與第二份練習卷單選題庫，涵蓋基本型別與運算子、字串與串列切片、字典與序對、迴圈與遞迴函式、模組套件與例外處理實務。',
            'badge': '進階Python',
            'color': 'amber',
            'totalQuestions': len(py_questions),
            'sections': py_sections_meta,
            'defaultTimeMinutes': 50,
            'passRate': 70,
        })

    with open(os.path.join('public', 'data', 'exams_meta.json'), 'w', encoding='utf-8') as f:
        json.dump(exams_meta, f, ensure_ascii=False, indent=2)

    print("Saved public/data/net_mgmt.json and public/data/exams_meta.json successfully!")


if __name__ == '__main__':
    main()
