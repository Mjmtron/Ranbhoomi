"""Weapon and equipment data tables."""

ORDER = ["M4", "AK", "MP5", "SHOTGUN", "PISTOL", "SNIPER"]

WEAPONS = {
    "M4": dict(name="M4A1 CARBINE", dmg=27, rpm=780, auto=True, mag=30, reload=2.2, hip=.050, ads=.009,
               recoil=.9, pen=2.0, range=70, pellets=1, snd="m4", noise=26, zoom=1.3, reserve=120, kind="rifle"),
    "AK": dict(name="AK-74 RIFLE", dmg=35, rpm=600, auto=True, mag=30, reload=2.5, hip=.062, ads=.014,
               recoil=1.4, pen=2.5, range=70, pellets=1, snd="ak", noise=28, zoom=1.3, reserve=120, kind="rifle"),
    "MP5": dict(name="MP5 SMG", dmg=20, rpm=900, auto=True, mag=30, reload=1.9, hip=.048, ads=.012,
                recoil=.5, pen=1.0, range=40, pellets=1, snd="mp5", noise=20, zoom=1.2, reserve=150, kind="smg"),
    "SHOTGUN": dict(name="M870 SHOTGUN", dmg=13, rpm=70, auto=False, mag=6, reload=0.55, hip=.095, ads=.060,
                    recoil=2.6, pen=1.0, range=25, pellets=8, snd="shotgun", noise=30, zoom=1.15, reserve=30,
                    kind="shotgun", per_shell=True),
    "PISTOL": dict(name="M9 PISTOL", dmg=30, rpm=420, auto=False, mag=12, reload=1.6, hip=.042, ads=.012,
                   recoil=.8, pen=1.0, range=45, pellets=1, snd="pistol", noise=16, zoom=1.2, reserve=48, kind="pistol"),
    "SNIPER": dict(name="M24 SNIPER", dmg=130, rpm=45, auto=False, mag=5, reload=3.2, hip=.12, ads=.0015,
                   recoil=3.2, pen=4.0, range=120, pellets=1, snd="sniper", noise=34, zoom=3.2, reserve=15,
                   kind="sniper", bolt=True),
}

EQUIP_ORDER = ["flash", "smoke", "frag", "breach"]
EQUIP_NAMES = {"flash": "FLASHBANG", "smoke": "SMOKE", "frag": "FRAG", "breach": "BREACH CHARGE"}
EQUIP_START = {"flash": 3, "smoke": 2, "frag": 2, "breach": 2}


class WeaponState:
    def __init__(self, wid, ammo_mult=1.0):
        self.id = wid
        d = WEAPONS[wid]
        self.mag = d["mag"]
        self.reserve = int(d["reserve"] * ammo_mult)
        self.supp = False

    @property
    def data(self):
        return WEAPONS[self.id]
