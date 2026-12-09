"""Bounded, server-side GLM routing. Never exposes credentials to clients."""
from collections import OrderedDict, deque
from threading import BoundedSemaphore, Lock
from time import monotonic
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
import json
import os


def setting(name, default, low, high):
    try:
        return max(low, min(high, int(os.environ.get(name, default))))
    except (ValueError, TypeError):
        return default


def glm_key():
    return (os.environ.get('GLM_API_KEY') or os.environ.get('ZAI_API_KEY') or '').strip()


def glm_model():
    return os.environ.get('GLM_MODEL', 'glm-4.7-flash').strip()


def providers():
    gemini = bool(os.environ.get('GEMINI_API_KEY', '').strip())
    if glm_key():
        return ['GLM'] + (['Gemini'] if gemini and os.environ.get('TRAFFIC_GEMINI_FALLBACK') == '1' else [])
    return ['Gemini'] if gemini else []


class ProviderUnavailable(Exception):
    def __init__(self, message, cooldown=60):
        super().__init__(message)
        self.cooldown = cooldown


class ProviderDeclined(Exception):
    pass


def ask_glm(system, question, context, history):
    model = glm_model()
    # Only allow the two text models listed as free in Z.ai pricing.
    # Do not silently substitute a paid model.
    if model not in {'glm-4.7-flash', 'glm-4.5-flash'}:
        raise ProviderUnavailable('GLM_MODEL phải là glm-4.7-flash hoặc glm-4.5-flash.', 300)
    messages = [{'role': 'system', 'content': system}]
    messages += [{'role': 'assistant' if h['role'] == 'model' else 'user',
                  'content': h['parts'][0]['text']} for h in history]
    messages.append({'role': 'user', 'content': json.dumps({'locationContext': context, 'question': question}, ensure_ascii=False)})
    payload = {'model': model, 'messages': messages, 'stream': False, 'max_tokens': 1000, 'temperature': 0.3}
    if model == 'glm-4.7-flash':
        payload['thinking'] = {'type': 'disabled'}
    request = Request('https://api.z.ai/api/paas/v4/chat/completions',
                      data=json.dumps(payload, ensure_ascii=False).encode('utf-8'),
                      headers={'Content-Type': 'application/json', 'Authorization': 'Bearer ' + glm_key()})
    try:
        with urlopen(request, timeout=25) as response:
            raw = response.read(1024 * 1024 + 1)
        if len(raw) > 1024 * 1024:
            raise ValueError('response too large')
        result = json.loads(raw)
        choice = result['choices'][0]
        if choice.get('finish_reason') == 'sensitive':
            raise ProviderDeclined('GLM không thể trả lời nội dung này.')
        answer = choice['message']['content']
        if not isinstance(answer, str) or not answer.strip():
            raise ValueError('empty reply')
        return answer.strip()
    except HTTPError as error:
        # Never send upstream error bodies or headers (may contain secrets) to users.
        code = error.code
        retry = error.headers.get('Retry-After', '') if error.headers else ''
        error.close()
        if code == 429:
            delay = min(3600, max(120, int(retry))) if retry.isdecimal() and len(retry) < 8 else 120
            raise ProviderUnavailable('GLM đang giới hạn lượt gọi.', delay) from None
        if code in {401, 402, 403, 404}:
            raise ProviderUnavailable(f'GLM chưa sẵn sàng (HTTP {code}). Kiểm tra key, quyền và hạn mức.', 300) from None
        if code >= 500 or code in {408, 409}:
            raise ProviderUnavailable(f'GLM tạm thời gặp lỗi HTTP {code}.') from None
        raise ProviderDeclined(f'GLM từ chối yêu cầu (HTTP {code}).') from None
    except (URLError, TimeoutError, OSError, ValueError, KeyError, IndexError, TypeError):
        raise ProviderUnavailable('Chưa nhận được phản hồi hợp lệ từ GLM.') from None


class RequestBudget:
    """Rolling minute per-user/global budget, bounded memory and concurrent calls."""
    def __init__(self, per_user=6, total=12, concurrent=2, clock=monotonic):
        self.per_user, self.total, self.clock = per_user, total, clock
        self.users = OrderedDict()
        self.global_calls = deque()
        self.cooldown = {}
        self.lock = Lock()
        self.slots = BoundedSemaphore(concurrent)

    @staticmethod
    def prune(queue, now):
        while queue and queue[0] <= now - 60:
            queue.popleft()

    def take(self, user_id, provider):
        with self.lock:
            now = self.clock()
            if self.cooldown.get(provider, 0) > now:
                return False, provider + ' đang tạm nghỉ sau lỗi hoặc giới hạn API.'
            self.prune(self.global_calls, now)
            if len(self.global_calls) >= self.total:
                return False, 'Trợ lý đang đạt giới hạn chung mỗi phút.'
            user = self.users.get(user_id)
            if user is None:
                # Global budget bounds the number of new live buckets; clean stale buckets.
                for key in list(self.users):
                    self.prune(self.users[key], now)
                    if not self.users[key]:
                        del self.users[key]
                user = self.users.setdefault(user_id, deque())
            self.prune(user, now)
            if len(user) >= self.per_user:
                return False, 'Bạn đã dùng hết lượt gọi AI trong phút này.'
            user.append(now)
            self.global_calls.append(now)
            return True, ''

    def pause(self, provider, seconds):
        with self.lock:
            self.cooldown[provider] = max(self.cooldown.get(provider, 0), self.clock() + seconds)


BUDGET = RequestBudget(setting('TRAFFIC_AI_PER_USER_MIN', 6, 1, 60),
                       setting('TRAFFIC_AI_GLOBAL_MIN', 12, 1, 120),
                       setting('TRAFFIC_AI_CONCURRENT', 2, 1, 4))


def route(user_id, callbacks, local):
    if not BUDGET.slots.acquire(blocking=False):
        return dict(local(), notice='Trợ lý AI đang bận; dùng diễn giải cục bộ, hãy thử lại sau.')
    notices = []
    try:
        for name, callback in callbacks:
            allowed, reason = BUDGET.take(user_id, name)
            if not allowed:
                notices.append(reason)
                continue
            try:
                result = callback()
            except ProviderDeclined as error:
                # A content refusal must not be routed around via another model.
                return {'answer': str(error), 'model': name, 'usedComparison': False}
            except ProviderUnavailable as error:
                BUDGET.pause(name, error.cooldown)
                notices.append(str(error))
                continue
            if notices:
                result['notice'] = ' '.join(notices) + ' Đã dùng ' + name + '.'
            return result
        result = local()
        result['notice'] = ' '.join(notices) + ' Đang dùng diễn giải cục bộ.'
        return result
    finally:
        BUDGET.slots.release()
