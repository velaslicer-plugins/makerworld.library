"""MakerWorld (built-in plugin, D-PLG-001 10): the Python port of the app's MakerWorldClient and its MakerWorld sign-in
(SignInWindow.MakerWorld).

The endpoints the MakerWorld web page uses (D-HOME-001 12.1, checked 2026-11-13; undocumented). Lists, search and details
are public; the 3MF download needs the Bambu account token (cookie "token" of the MakerWorld page, sent as bearer and
cookie). 401 / 403 on a call that sends it mean slicer.home.sign_in_required(). Failures: 4xx refusals are InvalidArgument,
everything else (network, time-out, 5xx / 408 / 429) IoError, the detail tagged with the HTTP status.
"""

import json
from urllib.parse import quote, urlsplit

from slicer import Cancelled, ErrorCode, Failure
from slicer.helpers import array, child, failure_code, long, number, plain_text, tagged, text
from slicer.home import Account, Detail, Download, Filament, Item, Page, Plate, Summary, sign_in_required
from slicer.templates import LibrarySource
from slicer.ui import page

SITE = "https://makerworld.com"
LIMITED = 418  # MakerWorld's answer while it limits downloads
STAFF_PICKS = "https://api.bambulab.com/v1/design-service/design/staffpick/"
COOKIE_SITES = (SITE, "https://bambulab.com")
PAGE_SIZE = 24


def _i32(value):
    """C# (int) of a long: unchecked, wraps."""
    return ((int(value) + 2 ** 31) % 2 ** 32) - 2 ** 31


def _escape(value):
    """Uri.EscapeDataString."""
    return quote(str(value), safe="-_.~")


def _parse(body):
    """JsonDocument.Parse: strict JSON (no NaN / Infinity)."""
    def reject(name):
        raise ValueError("'%s' is not valid JSON" % name)
    return json.loads(body, parse_constant=reject)


def _is_https(url):
    """Uri.TryCreate(url, Absolute) with the https scheme."""
    try:
        parts = urlsplit(url or "")
    except ValueError:
        return False
    return parts.scheme.lower() == "https" and bool(parts.netloc)


def _range(page_number):
    return "limit=%d&offset=%d" % (PAGE_SIZE, (page_number - 1) * PAGE_SIZE)


def _get(ctx, url, auth, token_override=None):
    """GET a MakerWorld endpoint: the root object of a 2xx answer. The token is a parameter for the account call: the
    stored token must not change under concurrent requests or a sign-out meanwhile."""
    sent = token_override if token_override is not None else ctx.token
    if auth and not sent:
        raise sign_in_required()
    headers = {"Accept": "application/json", "Accept-Language": ctx.language}
    if auth and sent:
        headers["Authorization"] = "Bearer " + sent
        headers["Cookie"] = "token=" + sent
    response = ctx.http.request("GET", url, headers=headers)
    body = response.text
    status = response.status
    # Failure classes as the app's IOnlineModelSource: 4xx refusals are not worth a later try, everything else may be.
    # A page that is not the API's JSON (Cloudflare's check, a gateway) is never about the sign-in (D-HOME-002).
    try:
        root = _parse(body)
    except ValueError as ex:
        raise Failure(failure_code(status), tagged(status, "MakerWorld answered HTTP %d with no JSON: %s" % (status, ex)))
    # 401 / 403 from the API: possibly the sign-in; the app asks the account before anything is forgotten.
    if status in (401, 403) and auth:
        raise sign_in_required()
    if not 200 <= status <= 299:
        raise Failure(failure_code(status), tagged(status, "MakerWorld: HTTP %d %s" % (status, text(root, "error"))))
    if not isinstance(root, dict):
        raise Failure(ErrorCode.InvalidArgument, "MakerWorld answered HTTP %d without an object." % status)
    return root


def _title(ctx, node):
    translated = text(node, "titleTranslated")
    return translated if translated and ctx.language != "en" else text(node, "title")


def _filaments(node, name):
    return [Filament(type=text(f, "type"), color=text(f, "color"), used_g=number(f, "usedG"), used_m=number(f, "usedM"))
            for f in array(node, name)]


def _page(ctx, url, page_number, staff_picks):
    got = _get(ctx, url, auth=False)
    items = []
    for h in array(got, "hits"):
        d = child(h, "design") if staff_picks else h
        if not isinstance(d, dict):
            continue
        creator = child(d, "designCreator")
        items.append(Summary(id=text(d, "id"), title=_title(ctx, d), creator=text(creator, "name"), avatar=text(creator, "avatar"),
                             cover=text(d, "cover"), downloads=_i32(long(d, "downloadCount")), likes=_i32(long(d, "likeCount")),
                             collects=_i32(long(d, "collectionCount"))))
    items = [m for m in items if m.id]
    total = long(got, "total")
    has_more = len(items) > 0 and (len(items) >= PAGE_SIZE if total <= 0 else page_number * PAGE_SIZE < total)
    return Page(models=items, page=page_number, has_more=has_more)


def _profile(ctx, i):
    model_info = child(child(i, "extention"), "modelInfo")
    nozzle = number(child(model_info, "compatibility"), "nozzleDiameter")
    plates = []
    for n, x in enumerate(array(model_info, "plates")):
        k = long(x, "index")
        plates.append(Plate(index=_i32(k if k > 0 else n + 1), name=text(x, "name"), seconds=_i32(long(x, "prediction")),
                            weight=number(x, "weight"), filaments=_filaments(x, "filaments"), thumbnail=text(child(x, "thumbnail"), "url")))
    return Item(id=text(i, "id"), title=_title(ctx, i), file_name="", file_size=long(child(model_info, "f3mf"), "size"),
                pictures=[u for u in (text(x, "url") for x in array(i, "pictures")) if u], weight=number(i, "weight"),
                seconds=_i32(long(i, "prediction")), nozzles=[nozzle] if nozzle > 0 else [],
                filaments=_filaments(i, "instanceFilaments"), plates=plates)


def _account(ctx, token):
    """The account behind a token (MakerWorld's own profile endpoint)."""
    got = _get(ctx, SITE + "/api/v1/user-service/my/profile", auth=True, token_override=token)
    return Account(token=token, nickname=text(got, "name") or text(got, "handle"), avatar=text(got, "avatar"))


def _ordered(cookies, sites):
    """The cookies of the sign-in snapshot in the order of the sites (cookies of an unknown site last)."""
    def key(site):
        return (site or "").rstrip("/").lower()
    order = [key(s) for s in sites]
    groups = [[c for c in cookies if key(c.site) == s] for s in order]
    rest = [c for c in cookies if key(c.site) not in order]
    return [c for g in groups for c in g] + rest


def judge_cookies(snapshot, valid, rejected, sites=COOKIE_SITES):
    """SignInWindow.MakerWorld: the first "token" cookie (in the order of the sites) that valid(value) accepts; a cookie it
    refuses is remembered in rejected and deleted, so the window waits for a real sign-in instead of closing at once with a
    token that fails again. None when no cookie holds a valid token."""
    for cookie in _ordered(snapshot.cookies, sites):
        if cookie.name != "token" or not cookie.value or cookie.value in rejected:
            continue
        if valid(cookie.value):
            return cookie.value
        rejected.add(cookie.value)
        snapshot.delete(cookie)
    return None


@page("template:library")
class MakerWorld(LibrarySource):
    """MakerWorld through the endpoints its web page uses."""

    lists = [("staffpick", "@Featured"), ("hotScore", "@Hot"), ("downloadCount", "@Most downloads"), ("likeCount", "@Most likes")]
    # The orders and time ranges of the site's search results (D-HOME-003, checked 2026-12-09): searchConfig.orderBy.designSearch of
    # the search page, in the site's order; the time range is designCreateSince (days, 0 = all time).
    sorts = [("score", "@sort.relevance"), ("downloadCount", "@sort.downloads"), ("hotScore", "@sort.popular"),
             ("likeCount", "@sort.likes"), ("newUploads", "@sort.newest"), ("boosts", "@sort.boosts")]
    periods = [("0", "@period.all"), ("1", "@period.day"), ("7", "@period.week"), ("30", "@period.month"), ("365", "@period.year")]
    model_link = SITE + "/models/{id}"
    search_needs_sign_in = False

    def list(self, ctx, key, page):
        if key == "staffpick":
            return _page(ctx, STAFF_PICKS + "?" + _range(page), page, staff_picks=True)
        return _page(ctx, SITE + "/api/v1/search-service/select/design2?keyword=&orderBy=" + _escape(key) + "&" + _range(page), page,
                     staff_picks=False)

    def search(self, ctx, keyword, page, sort="score", period="0"):
        since = "&designCreateSince=" + _escape(period) if period and period != "0" else ""
        return _page(ctx, SITE + "/api/v1/search-service/select/design2?keyword=" + _escape((keyword or "").strip()) + "&orderBy="
                     + _escape(sort or "score") + since + "&" + _range(page), page, staff_picks=False)

    def detail(self, ctx, model_id):
        d = _get(ctx, SITE + "/api/v1/design-service/design/" + _escape(model_id), auth=False)
        creator = child(d, "designCreator")
        images = []
        cover = text(d, "coverUrl")
        if cover:
            images.append(cover)
        for p in array(child(d, "designExtension"), "design_pictures"):
            u = text(p, "url")
            if u and u not in images:
                images.append(u)
        profiles = [p for p in (_profile(ctx, i) for i in array(d, "instances")) if p.id]
        summary = text(d, "summaryTranslated")
        return Detail(id=text(d, "id"), title=_title(ctx, d), creator=text(creator, "name"), avatar=text(creator, "avatar"),
                      description=plain_text(summary if summary and ctx.language != "en" else text(d, "summary")), images=images,
                      downloads=_i32(long(d, "downloadCount")), likes=_i32(long(d, "likeCount")),
                      collects=_i32(long(d, "collectionCount")), items=profiles)

    def download(self, ctx, model_id, item_id):
        """Signed 3MF address of one print profile (instance); needs the account token. MakerWorld answers HTTP 418 while it
        limits downloads (many in a short time): the user gets one plain line instead of "Download failed (418)" (owner 12-15)."""
        try:
            got = _get(ctx, SITE + "/api/v1/design-service/instance/" + _escape(item_id) + "/f3mf?type=download", auth=True)
        except Failure as failure:
            if not failure.detail.startswith("[" + str(LIMITED) + "]"):
                raise
            try:
                ctx.notify("@download.limited")
            except Failure:
                raise failure  # no line shown: keep "Download failed (418)"
            raise Cancelled(failure.detail)  # the line above is the whole message: no "Download failed (418)" card
        node = child(got, "data") if isinstance(child(got, "data"), dict) else got
        url = text(node, "url")
        if not _is_https(url):
            raise Failure(ErrorCode.InvalidArgument, "MakerWorld returned no download address.")
        return Download(url=url, name=text(node, "name"))

    def account(self, ctx, token):
        return _account(ctx, token)

    def sign_in(self, ctx):
        """The user signs in on MakerWorld itself; the token is the site's "token" cookie, taken once the account call
        accepts it (SignInWindow.MakerWorld)."""
        rejected = set()

        def valid(call, value):
            try:
                self.account(call, value)
                return True
            except Failure as failure:
                if failure.code == ErrorCode.Cancelled:
                    raise
                return False

        def judge(call, snapshot):
            return judge_cookies(snapshot, lambda value: valid(call, value), rejected)

        return ctx.ui.sign_in_web(title="@Sign in to MakerWorld", start=SITE + "/" + ctx.language, judge=judge,
                                  cookie_sites=list(COOKIE_SITES))
