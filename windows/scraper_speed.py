"""Install after the desktop metadata scraper defines its routes."""


def install_scraper_speed(namespace):
    import json
    import time
    from copy import deepcopy
    from functools import wraps
    from types import FunctionType

    resolve = namespace['_central_actor_profile_path']
    aliases = namespace['_profile_name_aliases']
    key = namespace['_actor_photo_name_key']
    original = namespace['_load_central_actor_profile']

    @wraps(original)
    def direct_profile(name):
        # The original resolver builds a list of every JSON file even on a
        # direct hit. Keep its collision handling and alias validation.
        target = resolve(name)
        if target:
            try:
                data = json.loads(target.read_text(encoding='utf-8'))
                if isinstance(data, dict) and key(name) in aliases(str(data.get('name') or target.stem), data):
                    return data
            except (OSError, json.JSONDecodeError):
                pass
        return original(name)

    namespace['_load_central_actor_profile'] = direct_profile

    # Also honor the final interval if a second job starts immediately.
    deadline = 0

    def batch(worker):
        @wraps(worker)
        def run(*args, **kwargs):
            # Each job fixes its provider, credential and lookup mode. Keep
            # the cache local and never share mutable candidate records.
            results = {}
            contacted = False

            def wait():
                remaining = deadline - time.monotonic()
                if remaining > 0:
                    time.sleep(remaining)

            class Interval:
                @staticmethod
                def sleep(seconds):
                    nonlocal deadline, contacted
                    if contacted:
                        deadline = time.monotonic() + seconds
                        contacted = False

            def lookup(fetch):
                @wraps(fetch)
                def search(title, *rest, **options):
                    nonlocal contacted
                    ident = (fetch, title)
                    if ident in results:
                        return deepcopy(results[ident])
                    wait()
                    contacted = True
                    items = fetch(title, *rest, **options)
                    if len(results) >= 24:
                        results.pop(next(iter(results)))
                    results[ident] = deepcopy(items)
                    return items
                return search

            def remote(action):
                @wraps(action)
                def apply(*a, **kw):
                    nonlocal contacted
                    wait()
                    contacted = True
                    return action(*a, **kw)
                return apply

            # Only the two outer folder loops use this clock. While the
            # interval runs, prepare the next local folder. Transport retry,
            # secondary searches, validation and writes keep their own code.
            scope = dict(worker.__globals__, time=Interval)
            for name in ('_fetch_candidates', '_fetch_tmdb_candidates', '_fetch_stashdb_candidates'):
                scope[name] = lookup(scope[name])
            for name in ('_enrich_tmdb_candidate', '_apply_candidate'):
                scope[name] = remote(scope[name])
            loop = FunctionType(worker.__code__, scope, worker.__name__, worker.__defaults__, worker.__closure__)
            loop.__kwdefaults__ = worker.__kwdefaults__
            return loop(*args, **kwargs)
        return run

    for job in ('_run_search', '_run_auto_search'):
        namespace[job] = batch(namespace[job])
