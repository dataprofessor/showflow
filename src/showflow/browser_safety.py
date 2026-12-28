"""Guarded browser policy. Agent sessions have no write or payment exception."""

import re
import unicodedata
from urllib.parse import urlsplit

from playwright.sync_api import Error as BrowserError

from .privacy import scrub


class ShowflowSafetyError(RuntimeError):
    """The browser could not establish that an operation was safe."""


def words(value):
    value = unicodedata.normalize("NFKC", value)
    value = re.sub(r"([a-z])([A-Z])", r"\1 \2", value)
    return re.sub(r"[^a-z0-9]+", " ", value.casefold()).strip()


_RISK = re.compile(
    r"\b(?:buy|purchase|pay|paywall|payments?|paypal|checkout|check out|cart|basket|order|"
    r"invoice|billing|billable|charge|refund|payout|donate|donation|deposit|withdraw|transfer|"
    r"sell|sell now|wire|withdrawal|exchange|financing|finance|loans?|mortgage|orders?|payments?|paying|recharge|charges?|fees?|deposits?|transfers?|balance|auto renew|cards?|credits?|debit|bank|banking|wallet|stripe|crypto|trade|trading|invest|stock|"
    r"subscribe|unsubscribe|subscriptions?|renew|upgrade|downgrade|trial|top up|redeem|"
    r"bid|book now|place bid|cash|claim|purchase|sell|mint|staking|topup|buy now|execute|launch job|quote|spend|generate|generation|render|inference|completions?|predict|"
    r"tokens?|paid|run job|api key|security|password|passkey|2fa|mfa|reset|"
    r"delete|remove|destroy|terminate|revoke|oauth|permissions?|grant|authorize|authorization|consent|"
    r"connect account|invite|publish|post|send|message|email|submit|share|confirm|accept|"
    r"place order|logout|log out|sign out|sign up|register|sign in|log in|login|signin)\b"
)
_AUTH = re.compile(
    r"\b(?:login|log in|sign in|signin|authenticate|session|sessions|verify|mfa|2fa)\b"
)
_GENERIC = re.compile(
    r"^(?:continue|proceed|ok|yes|next|done|go|apply|start|save|allow|agree|finish)$"
)
_MONEY = re.compile(r"[$€£¥₹₿]|\b(?:usd|eur|gbp|thb|jpy|cad|aud|cny|btc)\b", re.IGNORECASE)


def reject():
    raise ShowflowSafetyError("Blocked a sensitive, ambiguous or unapproved action")


def review_text(value, *, action=False, login=False):
    if not isinstance(value, str) or scrub(value) != value or _MONEY.search(value):
        reject()
    text = words(value)
    if login:
        text = _AUTH.sub(" ", text)
    if _RISK.search(text) or (
        action
        and (
            not text
            or _GENERIC.fullmatch(text)
            or not value.isascii()
            or re.search(r"^(?:checkout|paynow|buynow|addtocart|placeorder)", text)
        )
    ):
        reject()


def address(url, *, login=False):
    if (
        not isinstance(url, str)
        or not url.isprintable()
        or not url.isascii()
        or re.search(r"[\s\\@?#%]", url)
    ):
        reject()
    try:
        u = urlsplit(url)
        port = u.port
    except ValueError:
        reject()
    if not u.hostname or u.username is not None or u.hostname.endswith("."):
        reject()
    if u.scheme != "https" and not (
        u.scheme == "http" and u.hostname in ("127.0.0.1", "localhost", "::1")
    ):
        reject()
    if not re.fullmatch(r"[A-Za-z0-9._~/-]*", u.path) or any(
        x in (".", "..") for x in u.path.split("/")
    ):
        reject()
    host = f"[{u.hostname}]" if ":" in u.hostname else u.hostname
    if port is not None and port != (443 if u.scheme == "https" else 80):
        host += f":{port}"
    origin = u.scheme + "://" + host
    review_text(host)
    review_text(u.path, login=login)
    return origin, origin + (u.path or "/")


_INIT = """() => {
  const stop = e => {e.preventDefault();e.stopImmediatePropagation()};
  addEventListener('submit',stop,true);
  for(const type of ['pointerdown','mousedown','pointerup','mouseup']){
    addEventListener(type,e=>{
      const a=e.target.closest?.('a,button,summary');
      const armed=window.__sfArmed;
      if(!a || !armed || a!==armed.el || armed.html!==a.outerHTML) stop(e);
    },true);
  }
  addEventListener('click',e=>{
    const a=e.target.closest?.('a,button,input,[role=button],summary,[role=tab]');
    const armed=window.__sfArmed;
    window.__sfArmed=null;
    if(!a || !armed || a!==armed.el || armed.html!==a.outerHTML ||
       a.closest('form,[contenteditable=true]') || a.matches('[download],[target=_blank]')) stop(e);
  },true);
  for(const k of ['PaymentRequest','WebTransport','RTCPeerConnection','webkitRTCPeerConnection','open'])
    try{Object.defineProperty(window,k,{value:undefined,configurable:false})}catch{}
  try{Object.defineProperty(navigator,'sendBeacon',{value:()=>false})}catch{}
}"""


def validate_step(req):
    if not isinstance(req, dict):
        reject()
    action = req.get("action")
    keys = {
        "snapshot": {"query", "skip", "delta"},
        "visual_target": {"label"},
        "click": {"target", "expect", "caption", "narration", "delta"},
        "scroll_to": {"target", "caption", "narration"},
        "expect_visible": {"text"},
    }
    if not isinstance(action, str) or action not in keys or req.keys() - {"action"} - keys[action]:
        reject()
    args = {k: v for k, v in req.items() if k != "action"}
    for k, v in args.items():
        if k == "delta":
            if type(v) is not bool:
                reject()
        elif k == "skip":
            if type(v) is not int or not 0 <= v <= 100000:
                reject()
        elif not isinstance(v, str) or len(v) > 256 or scrub(v) != v:
            reject()
    required = {
        "visual_target": "label",
        "click": "target",
        "scroll_to": "target",
        "expect_visible": "text",
    }.get(action)
    if required and not args.get(required):
        reject()
    if action == "click":
        review_text(args["target"], action=True)
    return action, args


class Gate:
    """Allow reviewed pages and local static resources. Never follow a redirect implicitly."""

    def __init__(self, origin, pages, *, login_url=None, private=False):
        self.private = private or bool(login_url)
        self.origin = origin
        self.pages = frozenset(pages)
        self.login_url = login_url
        self.assets = self.pages
        self.blocked = False
        self.page = None
        self.document = None

    def verified(self, page):
        return not self.blocked and page is self.page and self.document == page.url

    def install(self, context):
        context.route("**/*", self.route)
        context.route_web_socket("**/*", self.socket)
        if not self.login_url:
            context.add_init_script(script=f"({_INIT})()")
        self.page = context.new_page()
        context.on("page", self.popup)
        self.page.on("dialog", self.dialog)
        return self.page

    def popup(self, page):
        self.blocked = True
        page.close()

    def dialog(self, dialog):
        self.blocked = True
        dialog.dismiss()

    def socket(self, socket):
        self.blocked = True
        socket.close()

    def redirect(self, req, response):
        reject()

    def authorize(self, req):
        kind = req.resource_type
        if req.method not in ("GET", "HEAD"):
            reject()
        if kind in ("image", "stylesheet", "font", "script", "media"):
            # Drop unrelated analytics, cross-site assets and signed resources.
            if self.private and req.url not in self.assets:
                return False
            if "?" in req.url or urlsplit(req.url).netloc != urlsplit(self.origin).netloc:
                return False
            if not re.search(
                r"\.(?:png|gif|webp|jpeg|jpg|ico|svg|css|woff2?|ttf|m?js|mp4|webm)$",
                req.url,
                re.IGNORECASE,
            ):
                return False
        elif kind not in ("document", "xhr", "fetch") or req.url not in self.pages:
            reject()
        origin, _ = address(req.url, login=req.url == self.login_url)
        if origin != self.origin:
            reject()

    def route(self, route):
        req = route.request
        response = None
        try:
            if self.blocked:
                return route.abort()
            kind = req.resource_type
            if {
                "x-http-method-override",
                "x-http-method",
                "x-method-override",
                "x-original-url",
                "x-rewrite-url",
            } & req.headers.keys():
                reject()
            if req.redirected_from or req.frame != self.page.main_frame:
                reject()
            if self.authorize(req) is False:
                return route.abort()
            response = route.fetch(max_redirects=0, timeout=15000)
            if 300 <= response.status < 400:
                self.redirect(req, response)
                # Never let Chromium follow a chain outside request interception.
                return route.fulfill(status=204, body="")
            if "attachment" in response.headers.get("content-disposition", "").lower():
                reject()
            if kind == "document":
                self.document = req.url if response.ok and response.url == req.url else None
            route.fulfill(response=response)
        except Exception:  # noqa: BLE001 - fail closed for any routing failure
            self.blocked = True
            try:
                route.abort()
            except BrowserError:
                return  # The blocked context may already be closed.
        finally:
            if response is not None:
                response.dispose()
