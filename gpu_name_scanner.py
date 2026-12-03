"""Lazy, batched Chinese NER shared by both builders (CUDA or CPU).

The model lives in a folder next to the app (``models/bert4ner-base-chinese``)
so every launch loads it straight from disk, fully offline. It is fetched from
Hugging Face only when that folder is missing or incomplete, and an existing
Hugging Face cache copy is migrated into it without re-downloading.
"""
import bisect
import json
import os
import re
import shutil
import sys
import threading

MODEL = 'shibing624/bert4ner-base-chinese'
REVISION = '5d660ed2aa9da482bf2d99c6bc8cf2ce66758f6a'
LABELS = ['I-ORG', 'B-LOC', 'O', 'B-ORG', 'I-LOC', 'I-PER',
          'B-TIME', 'I-TIME', 'B-PER']
TYPES = {'PER': 'PERSON', 'LOC': 'PLACE', 'ORG': 'ORG'}
_LOCK = threading.Lock()
# transformers.from_pretrained không an toàn khi hai model nạp cùng lúc ở hai luồng (khởi tạo trên
# thiết bị "meta" dùng chung trạng thái toàn cục): model nạp sau có thể còn trọng số rỗng → lỗi
# "Cannot copy out of meta tensor". Mọi lần import/nạp model (BERT lẫn Moxhi) đi qua khoá này.
LOAD_LOCK = threading.RLock()

# ── Bộ lọc ứng viên (ưu tiên không bỏ sót) ──
# Tên có thể chứa chữ số/chữ Latin (tên ngoại quốc) và dấu chấm giữa, nhưng phải
# có ít nhất một chữ Hán. Ngưỡng giữ thấp để ứng viên mơ hồ vẫn tới bảng duyệt;
# cột "Điểm" và bộ lọc sẵn có trong dialog đóng vai trò van chính xác.
NAME_RE = re.compile(r'(?=.*[\u3400-\u9fff])[\u3400-\u9fffA-Za-z0-9·]{1,40}\Z')
MIN_SCORE = 0.55


def is_name_shape(name):
    return bool(name) and NAME_RE.fullmatch(name) is not None


def keep_candidate(name, score):
    """Giữ tên đúng dạng, đủ điểm và từ 2 chữ trở lên.

    Tên 1 chữ quá dễ nhầm với một chữ thường trong câu, nên không bao giờ là
    ứng viên quét tên.
    """
    if len(name) < 2 or not is_name_shape(name):
        return False
    return score >= MIN_SCORE


def saved_spans(text, names):
    """Mọi vị trí của các tên đã lưu, để không đề xuất lại chúng."""
    names = sorted({n for n in (names or ()) if n}, key=lambda n: (-len(n), n))
    if not names:
        return []
    pattern = re.compile('|'.join(re.escape(n) for n in names))
    return [match.span() for match in pattern.finditer(text)]


def _overlaps(span, spans):
    start, end = span
    return any(start < other_end and other_start < end for other_start, other_end in spans)


def resolve_spans(found, text, saved=()):
    """Chọn span cuối cùng từ ``{(start, end, kind): score}``.

    - Bỏ ứng viên nằm trong một tên đã lưu (chỉ khi đúng vị trí đó).
    - Hai span khác loại được phép chồng nhau; cùng loại thì giữ span dài hơn.
    - Hai span cùng loại chỉ cách nhau một dấu · được nối lại.

    ``saved`` là danh sách (start, end) từ :func:`saved_spans`.
    """
    accepted = {}
    for (start, end, kind), score in sorted(
            found.items(), key=lambda item: (item[0][0], -(item[0][1] - item[0][0]))):
        if _overlaps((start, end), saved):
            continue
        spans = accepted.setdefault(kind, [])
        index = bisect.bisect_left([span[0] for span in spans], start)
        previous = spans[index - 1] if index else None
        following = spans[index] if index < len(spans) else None
        if (previous is not None and previous[1] > start) or (following is not None and following[0] < end):
            continue
        if previous is not None and text[previous[1]:start] == '·':
            previous[1] = end
            previous[3] = max(previous[3], score)
            continue
        spans.insert(index, [start, end, kind, score])
    merged = [tuple(span) for spans in accepted.values() for span in spans]
    merged.sort(key=lambda span: span[0])
    return merged


def _dictionary_spans(text, dictionary):
    """Non-overlapping longest-match spans for every dictionary name in text."""
    by_first = {}
    for name, kind in (dictionary or {}).items():
        if name:
            by_first.setdefault(name[0], []).append((name, kind))
    for group in by_first.values():
        group.sort(key=lambda item: -len(item[0]))
    spans = set()
    index = 0
    while index < len(text):
        for name, kind in by_first.get(text[index], ()):
            if text.startswith(name, index):
                spans.add((index, index + len(name), kind))
                index += len(name)
                break
        else:
            index += 1
    return spans


def snap_spans(text, dictionary, predicted):
    """Snap predictions to whole name phrases.

    Dictionary spans and predictions are merged and overlaps resolved by
    **longest span first**, so a whole name (from either side) always beats a
    shorter fragment. Dictionary spans win ties at equal length and position.
    """
    candidates = list(_dictionary_spans(text, dictionary))
    candidates.extend(tuple(span) for span in predicted)
    candidates.sort(key=lambda span: (-(span[1] - span[0]), span[0]))
    chosen = []
    for span in candidates:
        if any(span[0] < other[1] and other[0] < span[1] for other in chosen):
            continue
        chosen.append(span)
    return set(chosen)


_SESSION = None

MANIFEST = 'stv_model.json'
WEIGHTS = 'model.safetensors'
REQUIRED = ('config.json', WEIGHTS, MANIFEST)
ALLOW = ['config.json', 'vocab.txt', 'tokenizer.json', 'tokenizer_config.json',
         'special_tokens_map.json', WEIGHTS]


def _app_dir():
    """Same root rule as the builders: exe folder (minus dist) or source folder."""
    if getattr(sys, 'frozen', False):
        base = os.path.dirname(sys.executable)
        if os.path.basename(base).lower() == 'dist':
            base = os.path.dirname(base)
        return base
    return os.path.dirname(os.path.abspath(__file__))


def model_dir():
    """Local model folder; override with STV_NER_MODEL_DIR."""
    custom = os.environ.get('STV_NER_MODEL_DIR', '').strip()
    return os.path.abspath(custom) if custom else os.path.join(
        _app_dir(), 'models', MODEL.split('/')[-1])


def _read_manifest(path):
    try:
        with open(os.path.join(path, MANIFEST), encoding='utf-8') as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def custom_manifest(path):
    """True when the folder declares itself a fine-tuned model."""
    info = _read_manifest(path)
    return bool(info and info.get('custom'))


def is_installed(path=None):
    """True when the folder holds the pinned base model or a valid custom one.

    A custom (fine-tuned) folder must keep the exact label order so predictions
    cannot silently map to the wrong type.
    """
    path = path or model_dir()
    if not all(os.path.isfile(os.path.join(path, name)) for name in REQUIRED):
        return False
    if not any(os.path.isfile(os.path.join(path, name)) for name in ('vocab.txt', 'tokenizer.json')):
        return False
    info = _read_manifest(path)
    if info is None:
        return False
    if info.get('custom'):
        return info.get('labels') == LABELS
    return info.get('model') == MODEL and info.get('revision') == REVISION


def _write_manifest(path, source):
    with open(os.path.join(path, MANIFEST), 'w', encoding='utf-8') as fh:
        json.dump({'model': MODEL, 'revision': REVISION, 'source': source}, fh, indent=2)


def _replace_dir(staging, target):
    """Swap a finished staging folder into place so a crash never leaves half a model."""
    old = target + '.old'
    shutil.rmtree(old, ignore_errors=True)
    if os.path.isdir(target):
        os.replace(target, old)
    os.replace(staging, target)
    shutil.rmtree(old, ignore_errors=True)


def _migrate_from_hf_cache(target, progress):
    """Copy an already-downloaded HF cache snapshot into the app folder (no network)."""
    try:
        from huggingface_hub import snapshot_download
        cached = snapshot_download(MODEL, revision=REVISION, allow_patterns=ALLOW,
                                   local_files_only=True)
    except Exception:
        return False
    if not os.path.isfile(os.path.join(cached, WEIGHTS)):
        return False
    progress('Đang chép mô hình NER từ bộ nhớ đệm Hugging Face vào thư mục models…')
    staging = target + '.partial'
    shutil.rmtree(staging, ignore_errors=True)
    os.makedirs(staging)
    for name in os.listdir(cached):
        source = os.path.join(cached, name)
        if os.path.isfile(source):
            shutil.copyfile(source, os.path.join(staging, name))  # follows cache symlinks
    _write_manifest(staging, 'huggingface-cache')
    _replace_dir(staging, target)
    return True


def install_model(progress=None, force=False):
    """Make sure the model is in model_dir(); download (~400 MB) only if needed."""
    progress = progress or (lambda message: None)
    target = model_dir()
    if is_installed(target) and not force:
        return target
    os.makedirs(os.path.dirname(target), exist_ok=True)
    if not force and _migrate_from_hf_cache(target, progress) and is_installed(target):
        return target
    try:
        from huggingface_hub import snapshot_download
    except ImportError as exc:
        raise RuntimeError('Thiếu huggingface_hub (đi kèm transformers). Xem SCAN_NAMES.md.') from exc
    progress(f'Đang tải mô hình NER (~400 MB, chỉ một lần) vào {target}…')
    staging = target + '.partial'
    # Keep an interrupted download so the next attempt resumes instead of restarting.
    try:
        snapshot_download(MODEL, revision=REVISION, allow_patterns=ALLOW, local_dir=staging)
    except Exception as exc:
        raise RuntimeError('Không tải được mô hình NER. Kiểm tra kết nối Hugging Face '
                           f'hoặc chép sẵn thư mục mô hình vào {target}. Chi tiết: {exc}') from exc
    shutil.rmtree(os.path.join(staging, '.cache'), ignore_errors=True)
    _write_manifest(staging, 'download')
    if not is_installed(staging):
        raise RuntimeError(f'Tải mô hình NER chưa đủ file. Xoá {staging} rồi thử lại.')
    _replace_dir(staging, target)
    return target


def _load(progress):
    with LOAD_LOCK:
        return _load_model(progress)


def _load_model(progress):
    global _SESSION
    if _SESSION is not None:
        return _SESSION
    requested = model_dir()
    if custom_manifest(requested) and is_installed(requested):
        # A fine-tuned folder: load it in place, never download over it.
        path = requested
        progress('Đang nạp mô hình NER fine-tune từ máy…')
    else:
        path = install_model(progress)
        progress('Đang nạp mô hình NER từ máy…')
    # Model is on disk: from_pretrained(local_files_only=True) below makes no network call.
    # Do NOT set HF_HUB_OFFLINE globally — it would block moxhi_scanner from downloading its
    # own model later in the same process. PyTorch backend only.
    os.environ['USE_TF'] = '0'
    os.environ['USE_TORCH'] = '1'
    try:
        import torch
        from transformers import BertTokenizerFast, BertForTokenClassification
    except ImportError as exc:
        raise RuntimeError('Thiếu thư viện GPU NER. Xem SCAN_NAMES.md để cài đặt.') from exc
    requested = os.environ.get('STV_NER_DEVICE', 'auto').lower()
    if requested not in ('auto', 'cuda', 'cpu'):
        raise RuntimeError('STV_NER_DEVICE chỉ nhận auto, cuda hoặc cpu.')
    if requested == 'cuda' and not torch.cuda.is_available():
        raise RuntimeError('CUDA không khả dụng. Kiểm tra PyTorch CUDA và driver NVIDIA.')
    device = 'cuda' if requested != 'cpu' and torch.cuda.is_available() else 'cpu'
    try:
        tokenizer = BertTokenizerFast.from_pretrained(path, local_files_only=True)
        model = BertForTokenClassification.from_pretrained(
            path, local_files_only=True, use_safetensors=True, trust_remote_code=False)
    except Exception as exc:
        raise RuntimeError(f'Không nạp được mô hình NER từ {path}. Thư mục có thể hỏng: '
                           f'xoá nó để tải lại (xem SCAN_NAMES.md). Chi tiết: {exc}') from exc
    if [model.config.id2label.get(i) for i in range(len(LABELS))] != LABELS:
        raise RuntimeError('Mô hình NER có bộ nhãn không đúng phiên bản.')
    model.eval()
    if device == 'cuda':
        try:
            model.half().to(device)
        except torch.cuda.OutOfMemoryError:
            model.to('cpu').float()
            torch.cuda.empty_cache()
            device = 'cpu'
    _SESSION = torch, tokenizer, model, device
    return _SESSION


def preload(on_progress=None):
    """Load the model into memory ahead of the first scan (safe to call twice)."""
    with _LOCK:
        _load(on_progress or (lambda message: None))


def preload_in_background(on_progress=None, on_error=None):
    """Warm the model on a daemon thread so the first Scan Names is instant."""
    def run():
        try:
            preload(on_progress)
        except Exception as exc:  # the next real scan reports it again
            if on_error:
                on_error(exc)
    thread = threading.Thread(target=run, name='ner-preload', daemon=True)
    thread.start()
    return thread


def _decode(offsets, ids, scores):
    """Decode complete BIO spans; never accept a leading I fragment."""
    active = None
    for (start, end), label_id, score in zip(offsets, ids, scores):
        label = LABELS[label_id]
        prefix, _, kind = label.partition('-')
        continues = (active and prefix == 'I' and kind == active[2]
                     and start == active[1] and end > start)
        if continues:
            active[1] = end
            active[3].append(score)
            continue
        if active:
            yield active[0], active[1], active[2], sum(active[3]) / len(active[3])
            active = None
        if end > start and prefix == 'B' and kind in TYPES:
            active = [start, end, kind, [score]]
    if active:
        yield active[0], active[1], active[2], sum(active[3]) / len(active[3])


class NameScanner:
    def scan(self, text, existing_glossary=None, max_results=250, on_progress=None, dictionary=None):
        progress = on_progress or (lambda message: None)
        if not text.strip() or max_results <= 0:
            return []
        # Serialize access to the cached model, including device fallback.
        with _LOCK:
            return self._scan(text, existing_glossary or (), max_results, progress, dictionary or {})

    def _scan(self, text, glossary, limit, progress, dictionary=None):
        global _SESSION
        torch, tokenizer, model, device = _load(progress)
        saved = saved_spans(text, glossary)
        found = {}
        batch_size = 4 if device == 'cuda' else 2
        # Bound tokenizer memory for large novels; overlap gives edge context.
        step, window = 768, 896
        starts = range(0, len(text), step)
        cursor = 0
        while cursor < len(starts):
            batch_starts = starts[cursor:cursor + batch_size]
            pieces = [text[s:s + window] for s in batch_starts]
            encoded = tokenizer(pieces, return_tensors='pt', padding=True,
                                truncation=True, max_length=256, stride=48,
                                return_overflowing_tokens=True, return_offsets_mapping=True)
            offsets = encoded.pop('offset_mapping').tolist()
            mapping = encoded.pop('overflow_to_sample_mapping').tolist()
            try:
                rows = []
                # Overflow sequences also respect the GPU batch limit.
                for first in range(0, len(offsets), batch_size):
                    inputs = {k: v[first:first + batch_size].to(device) for k, v in encoded.items()}
                    with torch.inference_mode():
                        probs = model(**inputs).logits.float().softmax(-1)
                        scores, ids = probs.max(-1)
                    rows.extend(zip(ids.cpu().tolist(), scores.cpu().tolist()))
                    del inputs, probs, scores, ids
            except torch.cuda.OutOfMemoryError:
                # Discard partial inference and retry the same source batch.
                inputs = probs = scores = ids = None
                if batch_size > 1:
                    batch_size = max(1, batch_size // 2)
                else:
                    model.to('cpu').float()
                    device = 'cpu'
                    _SESSION = torch, tokenizer, model, device
                torch.cuda.empty_cache()
                progress(f'Thiếu VRAM: thử lại bằng {device.upper()}, lô {batch_size}.')
                continue
            for row, ((ids, scores), token_offsets) in enumerate(zip(rows, offsets)):
                source = batch_starts[mapping[row]]
                valid = [(a, b) for a, b in token_offsets if b > a]
                if not valid:
                    continue
                left, right = valid[0][0], valid[-1][1]
                for a, b, kind, score in _decode(token_offsets, ids, scores):
                    # An overlapping window will supply complete edge entities.
                    if (a == left and source + a > 0) or (b == right and source + b < len(text)):
                        continue
                    name = text[source + a:source + b]
                    if not keep_candidate(name, score):
                        continue
                    key = (source + a, source + b, kind)
                    found[key] = max(score, found.get(key, 0))
            cursor += len(batch_starts)
            progress(f'NER {device.upper()} — {min(100, cursor * 100 // len(starts))}%')
        resolved = resolve_spans(found, text, saved)
        scores = {(start, end, kind): score for start, end, kind, score in resolved}
        from_dictionary = set()
        if dictionary:
            snapped = snap_spans(text, dictionary, set(scores))
            from_dictionary = {span for span in snapped if span not in scores}
            resolved = [(start, end, kind, scores.get((start, end, kind), 0.95))
                        for start, end, kind in sorted(snapped)]
        entities = {}
        for start, end, kind, score in resolved:
            name = text[start:end]
            entry = entities.setdefault((name, kind), dict(
                cn=name, type=TYPES[kind], confidence=0, count=0, contexts=[],
                signals=[f'BERT NER / {device.upper()}'], suggested_vi=''))
            entry['count'] += 1
            entry['confidence'] = max(entry['confidence'], score)
            if (start, end, kind) in from_dictionary and 'Từ điển tên' not in entry['signals']:
                entry['signals'].append('Từ điển tên')
            if len(entry['contexts']) < 3:
                entry['contexts'].append(text[max(0, start-45):min(len(text), end+45)])
        progress(f'NER {device.upper()} hoàn tất — đang lấy gợi ý tên từ API…')
        return sorted(entities.values(), key=lambda v: (-v['count'], -v['confidence'], v['cn']))[:limit]


if __name__ == '__main__':
    # python gpu_name_scanner.py            -> download/verify the local model
    # python gpu_name_scanner.py --force    -> re-download it
    # python gpu_name_scanner.py --test     -> also run a small scan
    target = install_model(print, force='--force' in sys.argv)
    print('Mô hình NER sẵn sàng tại:', target)
    if '--test' in sys.argv:
        print(NameScanner().scan('王宏伟来自北京。', on_progress=print))
