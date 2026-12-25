"""The AI test users.

A persona is mostly a set of limits that code enforces: screen size, network
speed, the smallest text they can read, whether they use a mouse. The AI model
never sees what the person could not see, so it does not have to pretend.
"""

from dataclasses import asdict, dataclass, field

PHONE_UA = (
    "Mozilla/5.0 (Linux; Android 13; SM-A145F) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/140.0.0.0 Mobile Safari/537.36"
)
# Lighthouse's "slow 4G" profile: 1.6 Mbps down, 750 kbps up, 150 ms delay.
SLOW_4G = {"latency": 150, "downloadThroughput": 1_600_000 / 8, "uploadThroughput": 750_000 / 8}


@dataclass(frozen=True)
class Persona:
    id: str
    name: str
    about: str  # one line, shown on screen
    story: str  # told to the AI model
    width: int
    height: int
    phone: bool = False
    language: str = "en-IN"
    max_steps: int = 12
    patience_seconds: float = 15  # how long they wait for a page to load
    min_text_px: float = 0  # smaller text is hidden from them
    longest_english: int = 0  # longer English passages are hidden from them (0 = no limit)
    keyboard_only: bool = False
    network: dict | None = field(default=None)
    slow_cpu: int = 1

    def window(self) -> dict:
        options = {
            "viewport": {"width": self.width, "height": self.height},
            "locale": self.language,
            "network": self.network,
            "slow_cpu": self.slow_cpu,
        }
        if self.phone:
            options |= {"is_mobile": True, "has_touch": True, "user_agent": PHONE_UA, "device_scale_factor": 2}
        return options

    def public(self) -> dict:
        data = asdict(self)
        return {k: data[k] for k in ("id", "name", "about", "width", "height", "phone")}


PERSONAS = {
    p.id: p
    for p in (
        Persona(
            id="lakshmi", name="Lakshmi", about="First smartphone, reads Telugu, slow network",
            story="You are Lakshmi, 48. You got your first smartphone last year. You read Telugu well and only "
            "simple, short English. You look for familiar words and pictures, and you worry about pressing the wrong thing.",
            width=360, height=740, phone=True, language="te-IN", longest_english=12, network=SLOW_4G, slow_cpu=4,
            patience_seconds=20,
        ),
        Persona(
            id="arjun", name="Arjun", about="Impatient student on a phone",
            story="You are Arjun, 20, a college student. You are quick with apps, you skim, you never read long text, "
            "and you leave if something takes more than a few tries.",
            width=390, height=844, phone=True, max_steps=7, patience_seconds=5,
        ),
        Persona(
            id="joseph", name="Joseph", about="Weak eyesight, needs bigger text",
            story="You are Joseph, 67, a retired teacher. Your eyesight is weak. You read everything carefully before you press.",
            width=1280, height=720, min_text_px=14, patience_seconds=25,
        ),
        Persona(
            id="meera", name="Meera", about="Uses only a keyboard",
            story="You are Meera, 31, an accountant. An injury means you cannot use a mouse, so you move with the "
            "keyboard. You are good with computers.",
            width=1366, height=768, keyboard_only=True,
        ),
        Persona(
            id="ravi", name="Ravi", about="Careful shop owner on a laptop",
            story="You are Ravi, 39, and you own a small shop. You are careful with money and with your phone number. "
            "Before you trust a site you want to know the price, who runs it and how to contact them.",
            width=1280, height=800,
        ),
    )
}
