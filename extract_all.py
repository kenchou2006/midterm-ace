import sys
import os
import re
import json
import zipfile
import xml.etree.ElementTree as ET

try:
    import pymupdf as fitz
except ImportError:
    try:
        import fitz
    except ImportError:
        fitz = None

RAW_DIR = '題庫原檔'
PDF_FILENAME = '網路管理實務-1110112.pdf'
IOT_PPTX_FILENAME = '物聯網智慧應用及技術｜進階 100 題案例詳解.pptx'
INFOSEC_DIR = os.path.join(RAW_DIR, '資訊安全導論')
INFOSEC_EXAMS = [
    (1, '平時考1：資訊安全管理概論', '資訊安全導論115-1平時考1_已作答.docx', 0),
    (2, '平時考2：資訊安全技術概論', '資訊安全導論115-1平時考2_已作答.docx', 50),
]
INFOSEC_SECTION_DEFS = {
    1: '平時考1：資訊安全管理概論',
    2: '平時考2：資訊安全技術概論',
}

SECTION_DEFS = {
    1: '第一部分：網路架構、OSI 模型與傳輸媒體',
    2: '第二部分：IP 位址、子網路遮罩與路由技術',
    3: '第三部分：網路設備、無線網路與應用服務',
    4: '第四部分：網路安全、加解密與防火牆防護',
    5: '第五部分：網路故障排除、SNMP 管理與維運實務',
}

IOT_SECTION_DEFS = {
    1: '第一部分：感測與控制',
    2: '第二部分：資料與通訊',
    3: '第三部分：網路與識別',
    4: '第四部分：能源與交通',
    5: '第五部分：營運與決策',
}

IOT_DOMAIN_TO_SEC = {
    '感測與控制': 1,
    '資料與通訊': 2,
    '網路與識別': 3,
    '能源與交通': 4,
    '營運與決策': 5,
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


def join_slide_lines(text: str) -> str:
    """Join wrapped PPTX lines cleanly without inserting unwanted spaces in CJK text."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    result = ''
    for line in lines:
        result = smart_join(result, line)
    return result


def extract_iot_adv():
    pptx_path = os.path.join(RAW_DIR, IOT_PPTX_FILENAME)
    if not os.path.exists(pptx_path):
        print(f"[Notice] Source PPTX not found: {pptx_path}. Skipping IoT advanced extraction.")
        return None

    print(f"--- Processing {IOT_PPTX_FILENAME} ---")
    ns = {
        'a': 'http://schemas.openxmlformats.org/drawingml/2006/main',
        'p': 'http://schemas.openxmlformats.org/presentationml/2006/main',
    }

    questions = []
    with zipfile.ZipFile(pptx_path) as z:
        slides = sorted(
            [n for n in z.namelist() if re.match(r'^ppt/slides/slide\d+\.xml$', n)],
            key=lambda x: int(re.search(r'(\d+)', x).group(1)),
        )

        for idx, slide_name in enumerate(slides, 1):
            root = ET.fromstring(z.read(slide_name))
            sps = root.findall('./p:cSld/p:spTree/p:sp', ns)
            if len(sps) < 18:
                raise ValueError(f"Unexpected shape count ({len(sps)}) on slide {idx}")

            def get_shape_text(sp_idx: int) -> str:
                tx_body = sps[sp_idx].find('p:txBody', ns)
                if tx_body is None:
                    return ''
                paras = [
                    ''.join(t.text or '' for t in p.findall('.//a:t', ns))
                    for p in tx_body.findall('a:p', ns)
                ]
                return '\n'.join(paras).strip()

            case_header = get_shape_text(0)
            m_case = re.match(r'^(案例\s*\d+)[\s\u3000]+(.+)$', case_header)
            if not m_case:
                raise ValueError(f"Unexpected case header on slide {idx}: {case_header!r}")
            case_label = re.sub(r'\s+', ' ', m_case.group(1)).strip()
            domain = m_case.group(2).strip()
            if domain not in IOT_DOMAIN_TO_SEC:
                raise ValueError(f"Unknown domain on slide {idx}: {domain!r}")
            sec_id = IOT_DOMAIN_TO_SEC[domain]
            sec_name = IOT_SECTION_DEFS[sec_id]

            case_title = join_slide_lines(get_shape_text(1))
            case_ctx = join_slide_lines(get_shape_text(2))

            q_header = get_shape_text(3)
            m_qh = re.match(r'^第\s*(\d+)\s*題[\s\u3000]+(單選|複選)$', q_header)
            if not m_qh:
                raise ValueError(f"Unexpected question header on slide {idx}: {q_header!r}")
            q_type_raw = m_qh.group(2)
            is_multi = q_type_raw == '複選'

            topic_tag = join_slide_lines(get_shape_text(4))
            stem = join_slide_lines(get_shape_text(5))

            options = []
            for label_idx, text_idx in ((6, 7), (8, 9), (10, 11), (12, 13)):
                key = get_shape_text(label_idx).rstrip('.．').strip().upper()
                opt_text = join_slide_lines(get_shape_text(text_idx))
                if not key or not opt_text:
                    raise ValueError(f"Missing option on slide {idx} (shapes {label_idx}/{text_idx})")
                options.append({'key': key, 'text': opt_text})

            ans_raw = get_shape_text(15)
            ans_letters = sorted(set(re.findall(r'[A-E]', ans_raw.upper())))
            if not ans_letters:
                raise ValueError(f"Missing answer on slide {idx}: {ans_raw!r}")
            if is_multi and len(ans_letters) < 2:
                raise ValueError(f"Multiple-choice slide {idx} has fewer than 2 answers: {ans_raw!r}")
            if not is_multi and len(ans_letters) != 1:
                raise ValueError(f"Single-choice slide {idx} has !=1 answer: {ans_raw!r}")
            ans_str = ''.join(ans_letters)

            explanation = join_slide_lines(get_shape_text(17))

            # Extract embedded table as Markdown table
            tbl_md = ''
            tbls = root.findall('.//a:tbl', ns)
            if tbls:
                rows = []
                for tr in tbls[0].findall('a:tr', ns):
                    cells = [
                        re.sub(r'\s+', ' ', ''.join(t.text or '' for t in tc.findall('.//a:t', ns)).strip()).replace('|', '｜')
                        for tc in tr.findall('a:tc', ns)
                    ]
                    if any(cells):
                        rows.append(cells)
                if len(rows) >= 2:
                    header_line = '| ' + ' | '.join(rows[0]) + ' |'
                    sep_line = '| ' + ' | '.join(['---'] * len(rows[0])) + ' |'
                    body_lines = ['| ' + ' | '.join(r) + ' |' for r in rows[1:]]
                    tbl_md = '\n'.join([header_line, sep_line, *body_lines])

            parts = [f'【{case_label}｜{case_title}】（{topic_tag}）\n{case_ctx}']
            if tbl_md:
                parts.append(tbl_md)
            parts.append(stem)
            full_question = '\n\n'.join(parts)

            questions.append({
                'id': f'iot_adv_{sec_id}_{idx}',
                'globalIndex': idx,
                'examId': 'iot_adv',
                'section': sec_id,
                'sectionName': sec_name,
                'number': idx,
                'type': 'multiple' if is_multi else 'single',
                'typeLabel': '複選題' if is_multi else '單選題',
                'question': full_question,
                'options': options,
                'answer': ans_str,
                'explanation': explanation,
                'images': [],
                'page': idx,
            })

    return questions


def extract_infosec():
    if not os.path.isdir(INFOSEC_DIR):
        print(f"[Notice] Source directory not found: {INFOSEC_DIR}. Skipping InfoSec extraction.")
        return None

    ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
    questions = []
    global_index = 0
    # Known stray duplicate line in 資訊安全導論115-1平時考1_已作答.docx after Q14 option (D)
    known_stray_lines = {'例行工作可指派他人執行。'}

    for sec_id, sec_name, filename, num_offset in INFOSEC_EXAMS:
        docx_path = os.path.join(INFOSEC_DIR, filename)
        if not os.path.exists(docx_path):
            print(f"[Notice] Source DOCX not found: {docx_path}. Skipping InfoSec extraction.")
            return None

        print(f"--- Processing {filename} ---")
        with zipfile.ZipFile(docx_path) as z:
            root = ET.fromstring(z.read('word/document.xml'))

        body = root.find('w:body', ns)
        if body is None:
            raise ValueError(f"Missing document body in {filename}")

        tbl = body.find('w:tbl', ns)
        if tbl is None:
            raise ValueError(f"Missing answer table in {filename}")

        answers = {}
        for tr in tbl.findall('w:tr', ns)[1:]:
            cells = [
                ''.join(t.text or '' for t in tc.findall('.//w:t', ns)).strip()
                for tc in tr.findall('w:tc', ns)
            ]
            for i in range(0, len(cells) - 1, 2):
                if cells[i].isdigit() and cells[i + 1]:
                    answers[int(cells[i])] = cells[i + 1].upper()

        paras = [
            ''.join(t.text or '' for t in p.findall('.//w:t', ns)).strip()
            for p in body.findall('w:p', ns)
        ]

        raw_questions = []
        curr = None
        in_questions = False

        for p in paras:
            if not p:
                continue
            if re.match(r'^科目[一二三四五]：', p):
                in_questions = True
                continue
            if not in_questions:
                continue

            m_q = re.match(r'^(\d+)\.\s*(.+)$', p)
            if m_q:
                if curr is not None:
                    raw_questions.append(curr)
                curr = {
                    'raw_num': int(m_q.group(1)),
                    'stem': m_q.group(2).strip(),
                    'options': [],
                }
                continue

            if re.match(r'^\([A-E]\)', p) and curr is not None:
                parts = re.split(r'(?=\([A-E]\))', p)
                for part in parts:
                    part = part.strip()
                    if not part:
                        continue
                    m_opt = re.match(r'^\(([A-E])\)\s*(.+)$', part)
                    if not m_opt:
                        raise ValueError(f"Unmatched option fragment in {filename} Q{curr['raw_num']}: {part!r}")
                    curr['options'].append({
                        'key': m_opt.group(1),
                        'text': m_opt.group(2).strip(),
                    })
                continue

            if p in known_stray_lines:
                print(f"[Notice] Skipping stray line in {filename} Q{curr['raw_num'] if curr else '?'}: {p}")
                continue

            if curr is not None:
                if curr['options']:
                    curr['options'][-1]['text'] = smart_join(curr['options'][-1]['text'], p)
                else:
                    curr['stem'] = smart_join(curr['stem'], p)

        if curr is not None:
            raw_questions.append(curr)

        if not raw_questions:
            raise ValueError(f"No questions parsed from {filename}")

        for q in raw_questions:
            ans_key = q['raw_num'] - num_offset
            ans_str = answers.get(ans_key)
            if not ans_str:
                raise ValueError(f"Missing answer in {filename} Q{q['raw_num']} (table key {ans_key})")
            opt_keys = [o['key'] for o in q['options']]
            if len(q['options']) < 2:
                raise ValueError(f"Insufficient options in {filename} Q{q['raw_num']}")
            if any(ch not in opt_keys for ch in ans_str):
                raise ValueError(f"Answer {ans_str!r} not in options {opt_keys} for {filename} Q{q['raw_num']}")

            global_index += 1
            is_multi = len(ans_str) > 1
            questions.append({
                'id': f'infosec_{sec_id}_{global_index}',
                'globalIndex': global_index,
                'examId': 'infosec',
                'section': sec_id,
                'sectionName': sec_name,
                'number': global_index,
                'type': 'multiple' if is_multi else 'single',
                'typeLabel': '複選題' if is_multi else '單選題',
                'question': q['stem'],
                'options': q['options'],
                'answer': ''.join(sorted(ans_str)),
                'images': [],
                'page': q['raw_num'],
            })

    return questions


def main():
    os.makedirs(os.path.join('public', 'data'), exist_ok=True)
    net_mgmt_path = os.path.join('public', 'data', 'net_mgmt.json')

    if fitz is not None:
        questions = extract_network_management()
        print(f"Extracted total: {len(questions)} questions.")
        with open(net_mgmt_path, 'w', encoding='utf-8') as f:
            json.dump(questions, f, ensure_ascii=False, indent=2)
    elif os.path.exists(net_mgmt_path):
        print("[Notice] Missing Python dependency: pymupdf")
        print("[Notice] Using existing pre-compiled public/data/net_mgmt.json.")
        with open(net_mgmt_path, 'r', encoding='utf-8') as f:
            questions = json.load(f)
    else:
        print("[Error] Missing required Python package: pymupdf", file=sys.stderr)
        print("Please install it with: pip install -r requirements.txt", file=sys.stderr)
        sys.exit(1)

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

    iot_adv_path = os.path.join('public', 'data', 'iot_adv.json')
    iot_questions = extract_iot_adv()
    if iot_questions is not None:
        print(f"Extracted IoT advanced total: {len(iot_questions)} questions.")
        with open(iot_adv_path, 'w', encoding='utf-8') as f:
            json.dump(iot_questions, f, ensure_ascii=False, indent=2)
    elif os.path.exists(iot_adv_path):
        with open(iot_adv_path, 'r', encoding='utf-8') as f:
            iot_questions = json.load(f)

    if iot_questions:
        iot_sections_meta = []
        for sec_id, sec_name in IOT_SECTION_DEFS.items():
            count = len([q for q in iot_questions if q.get('section') == sec_id])
            iot_sections_meta.append({
                'id': sec_id,
                'name': f'{sec_name} ({count}題)',
                'count': count,
            })
        exams_meta.append({
            'id': 'iot_adv',
            'title': '物聯網智慧應用及技術',
            'subTitle': f'進階 100 題案例詳解 (共 {len(iot_questions)} 題)',
            'description': '完整收錄「物聯網智慧應用及技術｜進階 100 題案例詳解」五大領域 20 個實務案例（70 題單選、30 題複選），內含數據表格與詳細解析，涵蓋感測與控制、資料與通訊、網路與識別、能源與交通、營運與決策。',
            'badge': '物聯網進階',
            'color': 'emerald',
            'totalQuestions': len(iot_questions),
            'sections': iot_sections_meta,
            'defaultTimeMinutes': 60,
            'passRate': 70,
        })

    infosec_path = os.path.join('public', 'data', 'infosec.json')
    infosec_questions = extract_infosec()
    if infosec_questions is not None:
        print(f"Extracted InfoSec total: {len(infosec_questions)} questions.")
        with open(infosec_path, 'w', encoding='utf-8') as f:
            json.dump(infosec_questions, f, ensure_ascii=False, indent=2)
    elif os.path.exists(infosec_path):
        with open(infosec_path, 'r', encoding='utf-8') as f:
            infosec_questions = json.load(f)

    if infosec_questions:
        infosec_sections_meta = []
        for sec_id, sec_name in INFOSEC_SECTION_DEFS.items():
            count = len([q for q in infosec_questions if q.get('section') == sec_id])
            infosec_sections_meta.append({
                'id': sec_id,
                'name': f'{sec_name} ({count}題)',
                'count': count,
            })
        exams_meta.append({
            'id': 'infosec',
            'title': '資訊安全導論',
            'subTitle': f'115-1 平時考 1、2 完整題庫 (共 {len(infosec_questions)} 題)',
            'description': '完整收錄致理科技大學「資訊安全導論」115-1 平時考1（資訊安全管理概論）與平時考2（資訊安全技術概論）單選題庫，涵蓋 C.I.A. 三要素、ISO/IEC 27001、風險管理與個資法、網路防禦、加解密與滲透測試實務。',
            'badge': '資訊安全導論',
            'color': 'violet',
            'totalQuestions': len(infosec_questions),
            'sections': infosec_sections_meta,
            'defaultTimeMinutes': 60,
            'passRate': 70,
        })

    dbms_path = os.path.join('public', 'data', 'dbms.json')
    if os.path.exists(dbms_path):
        # 資料庫管理系統 HW10：題目與答案為手動建檔 (原檔 HTML 無解答)，直接讀取現有 JSON
        with open(dbms_path, 'r', encoding='utf-8') as f:
            dbms_questions = json.load(f)
        exams_meta.append({
            'id': 'dbms',
            'title': '資料庫管理系統',
            'subTitle': f'HW10 完整題庫 (共 {len(dbms_questions)} 題)',
            'description': '收錄「資料庫管理系統（上）」HW10 單選與複選題庫，涵蓋 SQL DDL、資料型態選擇、預設值、外部索引鍵關聯性限制（CASCADE / SET NULL）與條件約束。',
            'badge': '資料庫管理系統',
            'color': 'rose',
            'totalQuestions': len(dbms_questions),
            'sections': [{
                'id': 1,
                'name': f'HW10：SQL DDL、資料型態與關聯性限制 ({len(dbms_questions)}題)',
                'count': len(dbms_questions),
            }],
            'defaultTimeMinutes': 30,
            'passRate': 60,
        })

    with open(os.path.join('public', 'data', 'exams_meta.json'), 'w', encoding='utf-8') as f:
        json.dump(exams_meta, f, ensure_ascii=False, indent=2)

    print("Saved question banks and public/data/exams_meta.json successfully!")


if __name__ == '__main__':
    main()
