"""Hand-designed maps for the five built-in missions (blueprint format, see sim/level.py:build_blueprint).

Each map has its own silhouette, materials and flow so missions do not feel alike:
  1 Meridian Tower   - atrium ringed by offices, then a cross-shaped upper floor
  2 Garden Villa     - open garden approach, L-shaped villa, gatehouse and servants' quarters
  3 Dockside Yard    - open industrial yard with floodlights, hangars and barracks around it
  4 Cave Complex     - winding cave tunnels with a loop, leading to a concrete bunker and a server facility
  5 Fortress Compound- walled courtyards, gate approach, barracks wings and a two-storey keep
"""


def room(kind, codes="", **kw):
    d = dict(kind=kind, codes=codes)
    d.update(kw)
    return d


# ------------------------------------------------------------------ 1. Meridian Tower
M1_GROUND = dict(
    name="ATRIUM LEVEL", outer="CONCRETE", inner="DRYWALL", void="void_day", flicker=[],
    rects=dict(A=[13, 8, 30, 19], a=[0, 0, 9, 6], b=[11, 0, 20, 6], c=[22, 0, 31, 6], d=[33, 0, 43, 6],
               e=[0, 8, 11, 13], f=[0, 15, 11, 19], g=[32, 8, 43, 13], h=[32, 15, 43, 19],
               i=[0, 21, 9, 27], j=[11, 21, 20, 27], k=[22, 21, 31, 27], l=[33, 21, 43, 27]),
    rooms=dict(A=room("atrium", "rrRG", name="Central Atrium"), a=room("office", "Ri"), b=room("office", "Ra"),
               c=room("mess", "rm", name="Cafeteria"), d=room("office", "R"), e=room("storage", "Ha"),
               f=room("office", "Rv"), g=room("office", "G"), h=room("storage", "Ra"),
               i=room("stairs_up", ""), j=room("lobby", "r", name="Entrance Lobby"), k=room("lobby", "RRa"),
               l=room("bathroom", "Rv")),
    links=["a-b", "b-c", "c-d", "b-A", "c-A", "a-e", "d-g", "e-A", "g-A", "e-f", "g-h", "f-A", "h-A", "f-i", "h-l",
           "i-j", "j-k", "k-l", "j-A", "k-A"],
    stairs=[dict(room="i", dir="up", at=[4, 21], arrive=[4, 22])], start=[15, 25, -90])

M1_UPPER = dict(
    name="EXECUTIVE FLOORS", outer="CONCRETE", inner="DRYWALL", void="void_day", flicker=[],
    rects=dict(H=[19, 11, 24, 16], W=[0, 13, 17, 14], E=[26, 13, 43, 14], N=[21, 0, 22, 9], S=[21, 18, 22, 27],
               a=[0, 0, 8, 5], b=[10, 0, 19, 5], c=[24, 0, 33, 5], d=[35, 0, 43, 5],
               e=[0, 7, 8, 11], f=[10, 7, 17, 11], g=[26, 7, 33, 11], h=[35, 7, 43, 11],
               i=[0, 16, 8, 21], j=[10, 16, 17, 21], k=[26, 16, 33, 21], l=[35, 16, 43, 21],
               m=[10, 23, 19, 27], n=[24, 23, 33, 27], o=[35, 23, 43, 27], s=[0, 23, 8, 27]),
    rooms=dict(H=room("hall", "RS", name="Executive Hub"), W=room("corridor", "r"), E=room("corridor", "r"),
               N=room("corridor", ""), S=room("corridor", ""), a=room("bedroom", ""), b=room("office", "R"),
               c=room("office", "GR"), d=room("mess", ""), e=room("bathroom", "m"), f=room("office", "Rv"),
               g=room("storage", "H"), h=room("bedroom", ""), i=room("office", ""), j=room("storage", "a"),
               k=room("office", "R"), l=room("bedroom", "R"), m=room("lobby", ""), n=room("office", "Ra"),
               o=room("hall", "R"), s=room("stairs_down", "")),
    links=["H-W:open2", "H-E:open2", "H-N:open2", "H-S:open2", "b-N", "c-N", "m-S", "n-S", "e-W", "f-W", "i-W",
           "j-W", "g-E", "h-E", "k-E", "l-E", "a-b", "c-d", "e-f", "g-h", "i-j", "k-l", "n-o", "a-e", "b-f",
           "c-g", "d-h", "i-s", "j-m", "k-n", "l-o"],
    stairs=[dict(room="s", dir="down", at=[0, 23], arrive=[1, 23])], start=[4, 25, 0])

# ------------------------------------------------------------------ 2. Garden Villa
M2_VILLA = dict(
    name="GARDEN VILLA", outer="STONE", inner="ADOBE", void="void_night",
    rects=dict(V3=[0, 0, 10, 7], V1=[12, 0, 25, 7], V2=[27, 0, 36, 7], V4=[38, 0, 45, 7], V5=[0, 9, 8, 13],
               V6=[10, 9, 14, 13], V7=[16, 9, 29, 13], V8=[31, 9, 36, 13], V9=[38, 9, 45, 13],
               G=[0, 15, 35, 27], GH=[37, 16, 45, 21], SQ=[37, 23, 45, 27]),
    rooms=dict(V3=room("bedroom", "h", name="Master Bedroom"), V1=room("hall", "GR", name="Great Room"),
               V2=room("kitchen", "rc"), V4=room("office", "Gc", name="Study"), V5=room("bedroom", "h"),
               V6=room("bathroom", "c"), V7=room("mess", "GRRC", name="Dining Hall"), V8=room("storage", "Ra"),
               V9=room("bedroom", "h", name="Guest Room"), G=room("garden", "rr", name="Front Garden"),
               GH=room("bunker", "Rm", name="Gatehouse"), SQ=room("barracks", "R", name="Servants' Quarters")),
    links=["V3-V1", "V1-V2", "V2-V4", "V3-V5", "V1-V7", "V2-V8", "V4-V9", "V5-V6", "V6-V7", "V7-V8", "V8-V9",
           "V5-G", "V7-G", "V8-G", "G-GH", "GH-SQ", "G-SQ"],
    start=[2, 25, 0])

# ------------------------------------------------------------------ 3. Dockside Yard
M3_YARD = dict(
    name="DOCKSIDE YARD", outer="CONCRETE", inner="CONCRETE", void="void_night", light_scale=0.9,
    rects=dict(WH=[0, 0, 19, 6], OB=[21, 0, 29, 6], GR=[31, 0, 39, 6], GS=[41, 0, 47, 6], Y=[0, 8, 47, 20],
               BK=[0, 22, 13, 29], MS=[15, 22, 23, 29], CO=[25, 22, 35, 29], ST=[37, 22, 47, 29]),
    rooms=dict(WH=room("hangar", "HRr", name="Warehouse"), OB=room("office", "Gi", name="Dock Office"),
               GR=room("hangar", "RR", name="Garage"), GS=room("bunker", "R", name="Guard Post"),
               Y=room("yard", "rrrS", name="Container Yard",
                      furn=[["CRATE", 34], ["BARREL", 12], ["PILLAR", 0]]),
               BK=room("barracks", "RRr"), MS=room("mess", "R"), CO=room("office", "Ra", name="Command Cabin"),
               ST=room("storage", "Ra", name="Generator Store")),
    links=["WH-Y", "OB-Y", "GR-Y", "GS-Y", "BK-Y", "MS-Y", "CO-Y", "ST-Y", "WH-OB", "OB-GR", "GR-GS", "BK-MS",
           "MS-CO", "CO-ST"],
    lamps=[[8, 14, 6, .55], [24, 11, 6, .55], [40, 16, 6, .55], [24, 18, 5, .45], [8, 19, 5, .4]],
    start=[2, 18, 0])

# ------------------------------------------------------------------ 4. Cave Complex
M4_CAVES = dict(
    name="CAVE SYSTEM", style="underground", outer="ROCK", inner="ROCK", void="void_night", flicker=["tunnel", "bunker"],
    rects=dict(E=[0, 21, 9, 27], T1=[11, 23, 21, 25], C1=[23, 17, 33, 27], T2=[27, 11, 29, 15], C2=[21, 2, 35, 9],
               T3=[37, 4, 43, 6], BH=[37, 8, 43, 15], BS=[37, 17, 43, 22], ST=[37, 24, 43, 27], C3=[0, 2, 11, 11],
               T4=[3, 13, 5, 19], T5=[13, 5, 19, 7]),
    rooms=dict(E=room("cave", "", name="Entrance Cave"), T1=room("tunnel", "r", wall="ROCK"),
               C1=room("cave", "RRr", name="Lower Cavern"), T2=room("tunnel", "R", wall="ROCK"),
               C2=room("cave", "RRH", name="Great Cavern"), T3=room("tunnel", "r", wall="ROCK"),
               BH=room("bunker", "RRG", name="Bunker Hall"), BS=room("bunker", "Rm", name="Bunker Stores"),
               ST=room("stairs_down", ""), C3=room("cave", "Ra", name="Western Cavern"),
               T4=room("tunnel", "", wall="ROCK"), T5=room("tunnel", "R", wall="ROCK")),
    links=["E-T1:open3", "T1-C1:open3", "C1-T2:open3", "T2-C2:open3", "C2-T3:open3", "T3-BH", "BH-BS", "BS-ST",
           "E-T4:open3", "T4-C3:open3", "C3-T5:open3", "T5-C2:open3"],
    stairs=[dict(room="ST", dir="down", at=[40, 27], arrive=[40, 26])], start=[4, 25, 0])

M4_SERVER = dict(
    name="SERVER FACILITY", style="underground", outer="METAL", inner="METAL", void="void_night", flicker=["hall", "armoury"],
    rects=dict(U=[0, 10, 7, 16], CM=[9, 10, 39, 12], S1=[9, 2, 21, 8], S2=[23, 2, 35, 8], BK=[9, 14, 17, 20],
               OP=[19, 14, 29, 20], SO=[31, 14, 39, 20], GN=[41, 2, 49, 20], L1=[9, 22, 17, 27], L2=[19, 22, 29, 27],
               L3=[31, 22, 39, 27]),
    rooms=dict(U=room("stairs_up", ""), CM=room("corridor", "rr", name="Main Gallery"),
               S1=room("lobby", "R", name="Server Hall A"), S2=room("lobby", "GRt", name="Server Hall B"),
               BK=room("barracks", "RR"), OP=room("hall", "RRGS", name="Operations"), SO=room("storage", "H"),
               GN=room("hangar", "RRH", name="Generator Hall"), L1=room("storage", "Rm"), L2=room("armoury", "Ra"),
               L3=room("cell", "R")),
    links=["U-CM", "S1-CM", "S2-CM", "BK-CM", "OP-CM", "SO-CM", "CM-GN", "BK-L1", "OP-L2", "SO-L3"],
    stairs=[dict(room="U", dir="up", at=[0, 10], arrive=[1, 10])], start=[3, 13, 0])

# ------------------------------------------------------------------ 5. Fortress Compound
M5_FORT = dict(
    name="FORTRESS COURTYARDS", outer="STONE", inner="STONE", void="void_day",
    rects=dict(CY=[13, 9, 36, 20], GY=[13, 22, 36, 28], KL=[13, 0, 23, 7], KR=[25, 0, 36, 7], KS=[38, 0, 44, 7],
               WA=[0, 0, 11, 7], WB1=[0, 9, 11, 14], WB2=[0, 16, 11, 21], EB1=[38, 9, 49, 14], EB2=[38, 16, 49, 21],
               EA=[46, 0, 49, 7], SW=[0, 23, 11, 29], SE=[38, 23, 49, 29]),
    rooms=dict(CY=room("courtyard", "rrG", name="Inner Courtyard"), GY=room("courtyard", "r", name="Gate Approach"),
               KL=room("lobby", "RRa", name="Keep Hall"), KR=room("kitchen", "rG"), KS=room("stairs_up", ""),
               WA=room("armoury", "Hm"), WB1=room("barracks", "RRS"), WB2=room("barracks", "Rv"),
               EB1=room("mess", "GR"), EB2=room("storage", "Ha"), EA=room("cell", ""), SW=room("bunker", "R"),
               SE=room("bunker", "R")),
    links=["CY-GY:open2", "KL-CY", "KR-CY", "KL-KR", "KR-KS", "KS-EA", "WA-KL", "WA-WB1", "WB1-CY", "WB2-CY",
           "WB1-WB2", "WB2-SW", "EB1-CY", "EB2-CY", "EB1-EB2", "EB2-SE", "SW-GY", "SE-GY", "KS-EB1"],
    stairs=[dict(room="KS", dir="up", at=[41, 0], arrive=[41, 1])], start=[24, 27, -90])

M5_KEEP = dict(
    name="KEEP UPPER GALLERY", outer="STONE", inner="STONE", void="void_day", light_scale=0.9,
    rects=dict(GL=[0, 7, 33, 10], U1=[0, 0, 8, 5], U2=[10, 0, 18, 5], U3=[20, 0, 33, 5], U4=[0, 12, 8, 17],
               U5=[10, 12, 18, 17], U6=[20, 12, 28, 17], US=[30, 12, 33, 17]),
    rooms=dict(GL=room("corridor", "rr", name="Long Gallery"), U1=room("bedroom", "R"), U2=room("office", "Gi"),
               U3=room("hall", "GGHC", name="Commander's Hall"), U4=room("bedroom", "Rv"), U5=room("office", "R"),
               U6=room("lobby", "Ra"), US=room("stairs_down", "")),
    links=["U1-GL", "U2-GL", "U3-GL", "U4-GL", "U5-GL", "U6-GL", "U1-U2", "U2-U3", "U4-U5", "U5-U6", "U6-US",
           "US-GL"],
    stairs=[dict(room="US", dir="down", at=[33, 12], arrive=[32, 12])], start=[31, 15, 180])

BUILTIN = {
    1: dict(sub="Meridian Tower: a glass atrium ringed by offices, then the cross-shaped executive floors",
            floors=[M1_GROUND, M1_UPPER]),
    2: dict(sub="A walled villa: open garden approach, L-shaped house, gatehouse and servants' quarters",
            floors=[M2_VILLA]),
    3: dict(sub="An industrial dockside yard: floodlit containers between hangars and barracks",
            floors=[M3_YARD]),
    4: dict(sub="Cave tunnels with a flanking loop lead to a concrete bunker and a hidden server facility",
            floors=[M4_CAVES, M4_SERVER]),
    5: dict(sub="A walled fortress: gate approach, courtyards, barracks wings and a two-storey keep",
            floors=[M5_FORT, M5_KEEP]),
}
