import json
import os
import sys
V, F, D = "verified", "fictionalised", "disputed"
def it(text, status, note=None):
    d = {"text": text, "status": status}
    if note: d["note"] = note
    return d

def rm(kind, codes="", **kw):
    d = {"kind": kind, "codes": codes}; d.update(kw); return d

HAIFA_MAP = {"name": "OLD TOWN ALLEYS", "outer": "STONE", "inner": "STONE", "void": "void_day", "light_scale": 0.85,
  "rects": {"A1": [0,13,45,15], "A2": [21,0,23,11], "A3": [21,17,23,29],
            "H1": [0,0,9,5], "H2": [11,0,19,5], "H3": [0,7,9,11], "H4": [11,7,19,11],
            "H5": [25,0,33,5], "H6": [35,0,45,5], "H7": [25,7,33,11], "H8": [35,7,45,11],
            "H9": [0,17,9,22], "H10": [11,17,19,22], "H11": [0,24,9,29], "H12": [11,24,19,29],
            "Ca": [25,17,35,22], "Cb": [37,17,45,22], "Cc": [25,24,35,29], "Cd": [37,24,45,29]},
  "rooms": {"A1": rm("alley","rr",name="Main Street"), "A2": rm("alley","R",name="North Lane"), "A3": rm("alley","r",name="South Lane"),
            "H1": rm("bedroom","",floor="planks"), "H2": rm("kitchen","Ri",floor="cobble"), "H3": rm("storage","",floor="planks"),
            "H4": rm("hall","R",floor="planks"), "H5": rm("hall","Rm",floor="planks"), "H6": rm("bedroom","",floor="planks"),
            "H7": rm("storage","Ra",floor="cobble"), "H8": rm("kitchen","R",floor="cobble"), "H9": rm("bedroom","",floor="planks"),
            "H10": rm("hall","H",floor="planks"), "H11": rm("storage","",floor="cobble"), "H12": rm("bedroom","",floor="planks"),
            "Ca": rm("storage","Ra",name="Customs Hall",floor="cobble"), "Cb": rm("office","R",name="Customs Office",floor="planks"),
            "Cc": rm("hall","G",name="Bond Store",floor="cobble"), "Cd": rm("office","Rm",name="Harbourmaster",floor="planks")},
  "links": ["A2-A1:open3","A3-A1:open3","H2-A2","H4-A2","H5-A2","H7-A2","H1-H2","H3-H4","H1-H3","H2-H4","H5-H6","H7-H8","H5-H7","H6-H8",
            "H3-A1","H4-A1","H7-A1","H8-A1","H9-A1","H10-A1","Ca-A1","Cb-A1","H10-A3","H12-A3","Ca-A3","Cc-A3","H9-H10","H11-H12",
            "H9-H11","H10-H12","Ca-Cb","Cc-Cd","Ca-Cc","Cb-Cd"],
  "start": [1,14,0]}

KOHIMA_MAP = {"name": "TERRACED HILLSIDE", "style": "building", "outer": "PLANK", "inner": "PLANK", "void": "void_night", "light_scale": 0.8,
  "rects": {"TC": [14,8,31,19], "TW": [0,12,12,15], "TE": [33,12,45,15], "TN": [20,0,25,6], "TS": [20,21,25,29],
            "R1": [0,0,8,6], "R2": [10,0,18,6], "K1": [27,0,35,6], "K2": [37,0,45,6],
            "R4": [0,22,8,29], "R5": [10,22,18,29], "K3": [27,22,35,29], "K4": [37,22,45,29]},
  "rooms": {"TC": rm("desert","rrRS",name="Tennis Court"), "TW": rm("trench","r",name="West Trench"),
            "TE": rm("trench","rR",name="East Trench"), "TN": rm("trench","R",name="North Trench"), "TS": rm("trench","R",name="South Trench"),
            "R1": rm("bedroom","Rv",wall="STONE",floor="planks",name="Bungalow Bedroom"), "R2": rm("kitchen","Gm",wall="STONE",floor="planks",name="Bungalow Kitchen"),
            "K1": rm("bunker","RRa",wall="PLANK"), "K2": rm("bunker","R",wall="PLANK"),
            "R4": rm("storage","Ha",wall="STONE",floor="planks"), "R5": rm("bedroom","Ri",wall="STONE",floor="planks",name="Bungalow Study"),
            "K3": rm("bunker","R",wall="PLANK"), "K4": rm("bunker","Ra",wall="PLANK")},
  "links": ["TW-TC:open3","TE-TC:open3","TN-TC:open3","TS-TC:open3","R2-TN","R1-R2","K1-TN","K1-K2","R5-TS","R4-R5","K3-TS","K3-K4"],
  "lamps": [[22,13,6,.35],[5,13,4,.25]], "start": [2,13,0]}

LONGEWALA_MAP = {"name": "DESERT BORDER POST", "outer": "ADOBE", "inner": "ADOBE", "void": "void_day",
  "rects": {"DN": [0,0,45,6], "DW": [0,8,7,21], "BA": [9,8,18,14], "OF": [9,16,18,21], "CP": [20,8,31,21],
            "WT": [33,8,38,12], "MS": [33,14,40,21], "DE": [42,8,45,21], "DS": [0,23,45,29]},
  "rooms": {"DN": rm("desert","r",name="Northern Dunes"), "DW": rm("desert","R",name="Western Dunes"), "BA": rm("barracks","RRv",wall="ADOBE",floor="sand"),
            "OF": rm("office","Ri",wall="ADOBE",floor="sand",name="Post Office"), "CP": rm("courtyard","rrRH",floor="sand",name="Post Compound"),
            "WT": rm("bunker","RS",name="Watchtower",wall="ADOBE"), "MS": rm("mess","Rm",wall="ADOBE",floor="sand"),
            "DE": rm("desert","r",name="Eastern Dunes"), "DS": rm("desert","r",name="Southern Dunes")},
  "links": ["DN-BA","DN-CP:open3","DN-WT","DW-BA","DW-OF","BA-CP","OF-CP","CP-WT","CP-MS","WT-MS","DE-MS","DS-OF","DS-CP:open3",
            "DS-MS","DE-DS:open3","DW-DS:open3","DW-DN:open3","DE-DN:open3"],
  "start": [3,27,-90]}

CACTUS_MAP = {"name": "HARBOUR TOWN", "outer": "CONCRETE", "inner": "CONCRETE", "void": "void_night", "light_scale": 0.9,
  "rects": {"PL": [14,12,31,19], "HO1": [14,0,22,10], "HO2": [24,0,31,10], "WA": [0,0,12,10], "WB": [33,0,45,10],
            "CU": [0,12,12,19], "RS": [33,12,45,19], "QY": [0,21,45,28]},
  "rooms": {"PL": rm("courtyard","rr",name="Harbour Plaza"), "HO1": rm("office","hm",name="Harbour Offices"),
            "HO2": rm("office","Gh",name="Port Authority"), "WA": rm("hangar","HR",name="Cargo Shed"),
            "WB": rm("storage","Ra"), "CU": rm("office","Rh",name="Customs"), "RS": rm("office","Rm",name="Radio Room"),
            "QY": rm("quay","r",name="Quayside")},
  "links": ["PL-HO1","PL-HO2","HO1-HO2","WA-HO1","HO2-WB","WA-CU","WB-RS","CU-PL","RS-PL","CU-QY","RS-QY","PL-QY:open4"],
  "lamps": [[8,24,5,.5],[22,24,5,.5],[36,24,5,.5]], "start": [3,25,0]}

RAAHAT_MAP = {"name": "TRANSIT TERMINAL", "outer": "CONCRETE", "inner": "CONCRETE", "void": "void_day",
  "rects": {"G1": [0,0,11,4], "G2": [13,0,24,4], "G3": [26,0,37,4], "G4": [39,0,45,4], "TH": [8,6,37,17],
            "AW": [0,6,6,17], "AE": [39,6,45,17], "CI": [8,19,22,25], "BG": [24,19,37,25], "AP": [0,27,45,31]},
  "rooms": {"G1": rm("lobby","h",name="Gate 1"), "G2": rm("lobby","",name="Gate 2"), "G3": rm("lobby","hm",name="Gate 3"),
            "G4": rm("lobby","",name="Gate 4"), "TH": rm("atrium","",name="Departure Hall"), "AW": rm("office","h"),
            "AE": rm("storage","hm"), "CI": rm("hall","hh",name="Check-in"), "BG": rm("hangar","h",name="Baggage Hall"),
            "AP": rm("courtyard","",name="Apron")},
  "links": ["G1-G2","G2-G3","G3-G4","G1-TH","G2-TH","G3-TH","G4-AE","G1-AW","AW-TH","AE-TH","TH-CI","TH-BG","CI-BG","AP-CI","AP-BG"],
  "start": [3,29,-90]}

eras = [
    {"id": "ww1", "title": "WORLD WAR I", "years": "1914-1918"},
    {"id": "ww2", "title": "WORLD WAR II", "years": "1939-1945"},
    {"id": "post_independence", "title": "POST-INDEPENDENCE", "years": "1947-present"},
    {"id": "humanitarian", "title": "HUMANITARIAN AND EVACUATION (OPTIONAL)", "years": "non-combat"},
]

haifa = {
    "id": "haifa_1918", "era": "ww1", "title": "HAIFA, 1918", "location": "Haifa, Palestine", "date": "23 September 1918",
    "unlock_after": None, "optional": False, "non_combat": False,
    "protagonist": {"name": "Daffadar Ranjit Rao (fictional), Mysore Lancers", "status": F},
    "history": [
        it("On 23 September 1918 the Indian 15th (Imperial Service) Cavalry Brigade, part of the 5th Cavalry Division of the Desert Mounted Corps, was ordered to capture Haifa from Ottoman rearguard forces.", V),
        it("The brigade's cavalry came from the Indian princely states of Jodhpur, Mysore and Hyderabad. The Hyderabad Lancers had been detached to escort prisoners, so the Sherwood Rangers Yeomanry fought in their place.", V),
        it("The Mysore Lancers moved against the town from the east and north. Major Dalpat Singh, commanding the Jodhpur Lancers, was killed in the action and was awarded the Military Cross posthumously.", V),
        it("The Indian Army still marks 23 September as Haifa Day.", V),
    ],
    "scenario": [
        it("This is an invented small-unit scenario set during the capture of the town. It is not a recreation of the cavalry assault itself.", F),
        it("A fictional section of dismounted troopers must clear Ottoman rearguard riflemen and machine-gunners from the lanes, houses and a customs hall of an old port town. The street layout is invented, not a map of Haifa.", F),
    ],
    "radio": [[2.0, "Squadron: Dismount. The lanes and the customs hall are yours, Daffadar."],
              [14.0, "Squadron: Watch the rooftops and doorways. Something is covering the main street."]],
    "debrief": {
        "success": [
            it("Haifa and Acre were captured by the 15th (Imperial Service) Cavalry Brigade. The official account cited by Wikipedia records 8 Indians killed and 34 wounded.", V),
            it("The lanes and customs hall are cleared and the section rejoins the squadron. (Invented epilogue.)", F)],
        "fail": [it("The section is withdrawn and the building is taken by other troops. (Invented outcome.)", F)]},
    "sources": [
        {"title": "Battle of Haifa (1918) - Wikipedia", "url": "https://en.wikipedia.org/wiki/Battle_of_Haifa_(1918)"},
        {"title": "Dalpat Singh (soldier) - Wikipedia", "url": "https://en.wikipedia.org/wiki/Dalpat_Singh_(soldier)"},
        {"title": "Keeping alive the last great cavalry charge - Business Standard", "url": "https://www.business-standard.com/article/international/keeping-alive-the-last-great-cavalry-charge-113092200636_1.html"},
        {"title": "Indian Embassy commemorates Battle of Haifa heroes - The Tribune", "url": "https://www.tribuneindia.com/news/world/israel-indian-embassy-commemorates-battle-of-haifa-heroes/"}],
    "weapon_note": "Placeholder weapons until the Phase 3 catalogue: pistol (revolver/pistol), shotgun, bolt-action rifle (sniper model). No flashbangs or breaching charges in 1918.",
    "cfg": {"reinforce": False, "void": "void_day", "light_scale": 0.8, "theme": "period",
            "loadout": ["PISTOL", "SHOTGUN", "SNIPER"], "equip": {"flash": 0, "smoke": 0, "frag": 2, "breach": 0},
            "enemy_style": {"uni": [116, 100, 72], "pants": [92, 82, 62], "helmet": [98, 86, 62], "hat": "cap"}},
    "level": {
        "floors": [HAIFA_MAP],
        "objectives": [{"kind": "kill_all", "text": "Clear the lanes and the customs hall", "primary": True},
                       {"kind": "clear_rooms", "frac": 0.7, "text": "Clear 70% of rooms", "primary": False},
                       {"kind": "par_time", "t": 480, "text": "Finish within 8 minutes", "primary": False}]},
}

kohima = {
    "id": "kohima_1944", "era": "ww2", "title": "KOHIMA, 1944", "location": "Kohima, Nagaland (then Assam), India", "date": "April 1944",
    "unlock_after": "haifa_1918", "optional": False, "non_combat": False,
    "protagonist": {"name": "Havildar Gurmeet Singh (fictional), 161st Indian Infantry Brigade", "status": F},
    "history": [
        it("The Battle of Kohima was fought from 4 April to 22 June 1944 in three stages around Kohima, now the capital of Nagaland, during the Japanese offensive towards India.", V),
        it("The first defenders were the 1st Assam Regiment, detachments of the Assam Rifles and a scratch force of support troops. The 4th Battalion, Queen's Own Royal West Kent Regiment, from the 161st Indian Infantry Brigade, arrived in time to hold the ridge.", V),
        it("The rest of the 161st Indian Brigade, including the 1/1st Punjab Regiment and 4/7th Rajput Regiment, held positions at Jotsoma, two miles west, and sent forces forward to reinforce the ridge.", V),
        it("The siege was lifted on 18 April 1944 when the British 2nd Division and the 161st Indian Brigade pushed into the area north-west of Garrison Hill.", V),
        it("Sources give different strengths for the garrison (about 1,500 combatants, or 2,500 including non-combatants) and for the Japanese force (roughly 13,500 to 20,000).", D,
           "Figures depend on who is counted and on the source: National Army Museum 2,500 garrison; Kohima Museum 1,500 combatants; gov.uk 13,500 Japanese; Kohima Museum and Wikipedia 15,000-20,000."),
    ],
    "scenario": [
        it("This is an invented small-unit scenario after the siege was lifted. It is not an account of a named engagement.", F),
        it("A fictional platoon attached to the 161st Indian Brigade must clear Japanese troops from timber-revetted trenches, bunkers, a flattened court and a damaged bungalow at night. The map is invented: it borrows features typical of the Kohima ridge, not its real layout.", F),
    ],
    "radio": [[2.0, "Company: Platoon, clear the trench line and the bungalow. Keep the noise down."],
              [16.0, "Company: Expect a sniper on the open ground. Do not silhouette yourselves."]],
    "debrief": {
        "success": [
            it("Kohima was relieved on 18 April 1944, but the wider battle continued until 22 June 1944, when forces from Kohima and Imphal met at Milestone 109.", V),
            it("The position is cleared and the platoon holds it until dawn. (Invented epilogue.)", F)],
        "fail": [it("The platoon falls back to the ridge line and the bungalow is retaken later. (Invented outcome.)", F)]},
    "sources": [
        {"title": "The Battle of Imphal and Kohima - National Army Museum", "url": "https://www.nam.ac.uk/explore/battle-imphal"},
        {"title": "Kohima (UK Government WW2 booklet, PDF)", "url": "https://assets.publishing.service.gov.uk/government/uploads/system/uploads/attachment_data/file/30002/ww2_kohima.pdf"},
        {"title": "Veterans remember Kohima - gov.uk", "url": "https://www.gov.uk/government/news/veterans-remember-world-war-two-kohima-battle"},
        {"title": "Battle of the Tennis Court - Wikipedia", "url": "https://en.wikipedia.org/wiki/Battle_of_the_Tennis_Court"},
        {"title": "The Battle of Kohima - Kohima Museum", "url": "https://www.kohimamuseum.co.uk/the-battle-of-kohima"}],
    "weapon_note": "Placeholder weapons until the Phase 3 catalogue: submachine gun, pistol, shotgun and bolt-action rifle (sniper model) stand in for period weapons.",
    "cfg": {"reinforce": True, "void": "void_night", "light_scale": 0.7, "theme": "period",
            "loadout": ["MP5", "SHOTGUN", "PISTOL", "SNIPER"], "equip": {"flash": 0, "smoke": 1, "frag": 3, "breach": 0},
            "enemy_style": {"uni": [112, 104, 64], "pants": [96, 90, 58], "helmet": [96, 90, 58], "hat": "cap"}},
    "level": {
        "floors": [KOHIMA_MAP],
        "objectives": [{"kind": "kill_all", "text": "Clear the trenches and bungalow", "primary": True},
                       {"kind": "intel", "n": 1, "text": "Recover the officer's papers", "primary": False},
                       {"kind": "clear_rooms", "frac": 0.7, "text": "Clear 70% of rooms", "primary": False}]},
}

longewala = {
    "id": "longewala_1971", "era": "post_independence", "title": "LONGEWALA, 1971", "location": "Longewala, Rajasthan", "date": "4-7 December 1971",
    "unlock_after": "kohima_1944", "optional": False, "non_combat": False,
    "protagonist": {"name": "Naik Harbans Lal (fictional), infantry patrol", "status": F},
    "history": [
        it("The Battle of Longewala was fought on 4-7 December 1971 at a border post in the Thar Desert of Rajasthan during the Indo-Pakistani War of 1971.", V),
        it("Longewala had been a Border Security Force post. It was held by A Company, 23rd Battalion, Punjab Regiment, under Major Kuldip Singh Chandpuri, while the rest of the battalion was at Sadhewala. Chandpuri was awarded the Maha Vir Chakra.", V),
        it("After first light on 5 December, Indian Air Force Hawker Hunter and HF-24 Marut aircraft attacked the Pakistani armoured column.", V),
        it("Force numbers and tank losses differ by source: about 120-124 defenders against 2,000-3,000 attackers, 30 to about 55 tanks reported, and 22 to 36 tanks destroyed or abandoned in various accounts.", D,
           "Ranges taken from Wikipedia (30-40 tanks, 36 destroyed or abandoned), The Quint (22 tanks by the Hunters), The Week (124 defenders) and an encyclopedia mirror (43 T-59 and 12 Sherman)."),
        it("The battle became widely known through a popular Hindi film, but historians describe the real engagement as less dramatic than the film.", D,
           "The Week's account calls the film a highly romanticised rendition of the battle."),
    ],
    "scenario": [
        it("The real battle was a defensive stand against armour and air attack, which this game cannot represent. The mission is an invented infantry scenario in the same sector.", F),
        it("A fictional patrol must clear Pakistani infantry out of a captured desert post and the dunes around it, and recover their orders. The layout is invented, not a map of Longewala.", F),
    ],
    "radio": [[2.0, "Patrol leader: Post compound ahead. Clear the dunes, then the buildings."],
              [15.0, "Patrol leader: Their orders will be in the office. Find them."]],
    "debrief": {
        "success": [
            it("The Pakistani attack at Longewala was halted and the armoured column withdrew; the battle is regarded as an Indian victory.", V),
            it("The post is cleared and the orders recovered. (Invented epilogue.)", F)],
        "fail": [it("The patrol is pinned down and pulled back to the main position. (Invented outcome.)", F)]},
    "sources": [
        {"title": "Battle of Longewala - Wikipedia", "url": "https://en.wikipedia.org/wiki/Battle_of_Longewala"},
        {"title": "Kuldip Singh Chandpuri - Wikipedia", "url": "https://www.wikipedia.org/wiki/Kuldip_Singh_Chandpuri"},
        {"title": "Maj Chandpuri, the Longewala Maha Vir - The Tribune", "url": "https://www.tribuneindia.com/news/features/maj-chandpuri-the-longewala-maha-vir-309946"},
        {"title": "Battle of Longewala - USI Journal (PDF)", "url": "https://usiofindia.org/pdf/oct-dec%202008-37-40.pdf"},
        {"title": "The story of Indian warfare: Longewala - The Week", "url": "https://www.theweek.in/news/defence/2026/12/07/the-story-of-indian-warfare-dec-4-7-1971-battle-of-longewala-battle-of-battle-of-longewala.html"}],
    "weapon_note": "Placeholder weapons until the Phase 3 catalogue: the AK model stands in for a 7.62 mm battle rifle and the MP5 for a submachine gun.",
    "cfg": {"reinforce": False, "void": "void_day", "light_scale": 1.0, "theme": "period",
            "loadout": ["AK", "MP5", "PISTOL"], "equip": {"flash": 0, "smoke": 2, "frag": 2, "breach": 1},
            "enemy_style": {"uni": [102, 104, 76], "pants": [90, 92, 68], "helmet": [88, 92, 64], "hat": "helmet"}},
    "level": {
        "floors": [LONGEWALA_MAP],
        "objectives": [{"kind": "kill_all", "text": "Clear the post and its dunes", "primary": True},
                       {"kind": "intel", "n": 1, "text": "Recover the enemy orders", "primary": False},
                       {"kind": "par_time", "t": 540, "text": "Finish within 9 minutes", "primary": False}]},
}

cactus = {
    "id": "cactus_1988", "era": "post_independence", "title": "OPERATION CACTUS, 1988", "location": "Malé, Maldives", "date": "3-4 November 1988",
    "unlock_after": "longewala_1971", "optional": False, "non_combat": False,
    "protagonist": {"name": "Havildar Anil Thapa (fictional), paratrooper section", "status": F},
    "history": [
        it("On 3 November 1988 mercenaries attempted a coup against President Maumoon Abdul Gayoom of the Maldives. Gayoom appealed for help and India launched Operation Cactus.", V),
        it("Indian Air Force Il-76 aircraft airlifted elements of the 50th Independent Parachute Brigade, including the 6th Battalion, the Parachute Regiment, from Agra to Hulhule airport near Malé.", V),
        it("The paratroopers secured the airfield, crossed to Malé in commandeered boats and rescued President Gayoom. The operation involved the Army, Air Force and Navy.", V),
        it("Accounts differ on how quickly the troops arrived (about nine or about sixteen hours after the appeal), on the distance flown (roughly 2,000 to 3,700 km) and on the number of mercenaries (roughly 100 to 300).", D,
           "Sources: Wikipedia (100-200 mercenaries, nine hours, 3,707 km), Zee News (200-300 mercenaries), GKToday (sixteen hours, 2,000+ km), The Better India (sixteen hours or nine by some accounts)."),
    ],
    "scenario": [
        it("This is an invented small-unit scenario set during the operation. It is not an account of a specific action.", F),
        it("A fictional paratrooper section must clear a harbour plaza, offices and quay, and bring the civilians held inside to safety. The layout is invented, not a map of Malé.", F),
    ],
    "radio": [[2.0, "Section leader: Civilians are held inside. Identify before you shoot."],
              [13.0, "Section leader: Free them where you find them, then get them out."]],
    "debrief": {
        "success": [
            it("The coup attempt was defeated and President Gayoom was rescued. The Maldives marks the day the paratroopers arrived with a national holiday.", V),
            it("The harbour area is secured and the civilians are safe. (Invented epilogue.)", F)],
        "fail": [it("The section is relieved by a second wave. (Invented outcome.)", F)]},
    "sources": [
        {"title": "1988 Maldives coup attempt - Wikipedia", "url": "https://en.wikipedia.org/wiki/1988_Maldives_coup_attempt"},
        {"title": "50th Parachute Brigade (India) - Wikipedia", "url": "https://en.wikipedia.org/wiki/50th_Parachute_Brigade_(India)"},
        {"title": "Operation Cactus - GKToday", "url": "https://gktoday.in/operation-cactus"},
        {"title": "The story of Indian warfare: Operation Cactus - The Week", "url": "https://www.theweek.in/news/defence/2026/11/02/the-story-of-indian-warfare-nov-3-1988-into-operations-with-a-tourist-map-operation-cactus-in-the-maldives.html"}],
    "weapon_note": "Placeholder weapons until the Phase 3 catalogue: AK model (battle rifle), MP5 (submachine gun), pistol.",
    "cfg": {"reinforce": False, "void": "void_night", "light_scale": 0.9, "theme": "modern",
            "loadout": ["AK", "MP5", "PISTOL"], "equip": {"flash": 2, "smoke": 2, "frag": 1, "breach": 1},
            "hostage_label": "civilian", "hostage_verb": "Free",
            "enemy_style": {"uni": [58, 62, 74], "pants": [48, 46, 42], "helmet": [40, 40, 44], "hat": "cap"}},
    "level": {
        "floors": [CACTUS_MAP],
        "objectives": [{"kind": "rescue", "text": "Bring all trapped civilians to safety", "primary": True},
                       {"kind": "no_hostage_loss", "text": "No civilians lost", "primary": True},
                       {"kind": "clear_rooms", "frac": 0.6, "text": "Clear 60% of rooms", "primary": False}]},
}

raahat = {
    "id": "raahat_2015", "era": "humanitarian", "title": "OPERATION RAAHAT, 2015", "location": "Yemen and Djibouti", "date": "March-April 2015",
    "unlock_after": None, "optional": True, "non_combat": True,
    "protagonist": {"name": "Lieutenant Meera Iyer (fictional), evacuation team", "status": F},
    "history": [
        it("Operation Raahat evacuated Indian citizens and foreign nationals from Yemen during the 2015 conflict. At Aden, INS Sumitra took evacuees aboard on the night of 31 March to 1 April, amid bombardment and gunfire.", V),
        it("Air India and the Indian Air Force flew evacuees out from Sanaa via Djibouti, with air evacuation starting on 3 April 2015.", V),
        it("Reported totals differ: 5,600 people (4,640 Indians) in April 2015 press reports, 6,688 in a statement to Parliament that month, and 6,710 (4,748 Indians and 1,962 foreign nationals) in a 2016 Rajya Sabha reply. The end dates also vary between sources.", D,
           "Sources: Wikipedia and OneIndia (5,600), Deccan Herald reporting the External Affairs Minister's statement (6,688), Rajya Sabha question 240 of 11 Aug 2016 (6,710)."),
    ],
    "scenario": [
        it("No combat takes place in this mission. It is an invented scenario about guiding evacuees through a transit terminal.", F),
        it("A fictional evacuation team must find the stranded evacuees, help each one, and bring all of them out safely. No enemies appear.", F),
    ],
    "radio": [[2.0, "Team lead: Evacuees are scattered through the terminal. Find each one and help them."],
              [14.0, "Team lead: Stay calm and move them out one at a time."]],
    "debrief": {
        "success": [
            it("Operation Raahat is recorded as one of India's largest evacuations from a conflict zone; official totals vary by source (see the disputed note).", D,
               "Totals are given as 5,600, 6,688 and 6,710 depending on the source and date."),
            it("Every evacuee in the building is safe. (Invented epilogue.)", F)],
        "fail": [it("The team regroups and tries again. (Invented outcome.)", F)]},
    "sources": [
        {"title": "Operation Raahat - Wikipedia", "url": "https://en.wikipedia.org/wiki/Operation_Raahat"},
        {"title": "Operation Evacuation - Operation Rahat - Indian Navy", "url": "https://www.indiannavy.nic.in/node/1384"},
        {"title": "Rajya Sabha reply, question 240, 11 Aug 2016 (PDF)", "url": "https://rsdebate.nic.in/bitstream/123456789/663908/2/PQ_240_11082016_U2799_p67_p69.pdf"},
        {"title": "India evacuates 5,600 from Yemen - OneIndia", "url": "https://www.oneindia.com/india/india-evacuates-5600-from-yemen-200-indians-unwilling-leave-1712879.html"},
        {"title": "Yemen: India evacuation statement - Deccan Herald", "url": "https://www.deccanherald.com/amp/story/india%2Findian-embassy-yemen-shifted-djibouti-2123761"}],
    "weapon_note": "Non-combat mission: you carry only a sidearm for self-defence. Evacuees are shown with the existing hostage models.",
    "cfg": {"reinforce": False, "void": "void_day", "light_scale": 1.0, "theme": "modern",
            "loadout": ["PISTOL"], "equip": {"flash": 0, "smoke": 0, "frag": 0, "breach": 0},
            "hostage_label": "evacuee", "hostage_verb": "Help"},
    "level": {
        "floors": [RAAHAT_MAP],
        "objectives": [{"kind": "rescue", "text": "Help every evacuee reach safety", "primary": True},
                       {"kind": "no_hostage_loss", "text": "No evacuees lost", "primary": True},
                       {"kind": "par_time", "t": 480, "text": "Finish within 8 minutes", "primary": False}]},
}

data = {"id": "historical", "title": "Historical Campaign", "version": 1,
        "notes": "Sample campaign for Phase 2. Every story text carries a verification status; see docs/HISTORICAL_CONTENT_POLICY.md.",
        "eras": eras, "missions": [haifa, kohima, longewala, cactus, raahat]}
out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "campaigns", "historical.json")
json.dump(data, open(out, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print("written", out)
