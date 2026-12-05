"""
mock_data.py
Realistic mock data for the Customer (Traveler) prototype of
Our Travel Companion v1.0.0 (Pakistan & South Asia focus).

All prices are in PKR. Coordinates are real so that distances (and therefore
fare estimates) behave sensibly. In production this module would be replaced
by the third-party fare / hotel APIs described in the PRD assumptions.
"""

# ---------------------------------------------------------------------------
# Cities that can be picked in From / To (FR1 - pre-set list for non-technical
# users). "short" is the pill label used on the itinerary (ISB, Pesh, Lhr ...).
# ---------------------------------------------------------------------------
CITIES = {
    # Pakistan
    "karachi":    {"name": "Karachi",    "short": "Khi",   "code": "KHI", "country": "Pakistan", "region": "local", "lat": 24.8607, "lng": 67.0011, "airport": True,  "rail": True},
    "lahore":     {"name": "Lahore",     "short": "Lhr",   "code": "LHE", "country": "Pakistan", "region": "local", "lat": 31.5204, "lng": 74.3587, "airport": True,  "rail": True},
    "islamabad":  {"name": "Islamabad",  "short": "ISB",   "code": "ISB", "country": "Pakistan", "region": "local", "lat": 33.6844, "lng": 73.0479, "airport": True,  "rail": True},
    "peshawar":   {"name": "Peshawar",   "short": "Pesh",  "code": "PEW", "country": "Pakistan", "region": "local", "lat": 34.0151, "lng": 71.5249, "airport": True,  "rail": True},
    "quetta":     {"name": "Quetta",     "short": "Qta",   "code": "UET", "country": "Pakistan", "region": "local", "lat": 30.1798, "lng": 66.9750, "airport": True,  "rail": True},
    "multan":     {"name": "Multan",     "short": "Mux",   "code": "MUX", "country": "Pakistan", "region": "local", "lat": 30.1575, "lng": 71.5249, "airport": True,  "rail": True},
    "faisalabad": {"name": "Faisalabad", "short": "Fsd",   "code": "LYP", "country": "Pakistan", "region": "local", "lat": 31.4504, "lng": 73.1350, "airport": True,  "rail": True},
    "swat":       {"name": "Swat",       "short": "Swat",  "code": "SWT", "country": "Pakistan", "region": "local", "lat": 35.2227, "lng": 72.4258, "airport": False, "rail": False},
    "gilgit":     {"name": "Gilgit",     "short": "Glt",   "code": "GIL", "country": "Pakistan", "region": "local", "lat": 35.9208, "lng": 74.3083, "airport": True,  "rail": False},
    "naran":      {"name": "Naran",      "short": "Naran", "code": "NRN", "country": "Pakistan", "region": "local", "lat": 34.9090, "lng": 73.6505, "airport": False, "rail": False},
    "skardu":     {"name": "Skardu",     "short": "Skd",   "code": "KDU", "country": "Pakistan", "region": "local", "lat": 35.2971, "lng": 75.6333, "airport": True,  "rail": False},
    # International
    "dubai":      {"name": "Dubai",      "short": "DXB",   "code": "DXB", "country": "UAE",          "region": "international", "lat": 25.2048, "lng": 55.2708,  "airport": True, "rail": False},
    "beijing":    {"name": "Beijing",    "short": "PEK",   "code": "PEK", "country": "China",        "region": "international", "lat": 39.9042, "lng": 116.4074, "airport": True, "rail": False},
    "makkah":     {"name": "Makkah",     "short": "Mkh",   "code": "JED", "country": "Saudi Arabia", "region": "international", "lat": 21.3891, "lng": 39.8579,  "airport": True, "rail": False},
    "tokyo":      {"name": "Tokyo",      "short": "TYO",   "code": "HND", "country": "Japan",        "region": "international", "lat": 35.6762, "lng": 139.6503, "airport": True, "rail": False},
    "new-york":   {"name": "New York",   "short": "NYC",   "code": "JFK", "country": "USA",          "region": "international", "lat": 40.7128, "lng": -74.0060, "airport": True, "rail": False},
}

# Mountain destinations are reached by road with a private car / jeep.
MOUNTAIN_CITIES = {"swat", "gilgit", "naran", "skardu"}

# ---------------------------------------------------------------------------
# Trending destinations shown as landmark cards (NFR6).
# "rank" decides the order in Minimalist view (top 3 shown, rest behind More).
# ---------------------------------------------------------------------------
TRENDING = {
    "international": [
        {"id": "dubai",    "city": "dubai",    "label": "Dubai",        "landmark": "Burj Khalifa",          "art": "burj",    "mega_order": 1, "rank": 1},
        {"id": "china",    "city": "beijing",  "label": "China",        "landmark": "Great Wall of China",   "art": "wall",    "mega_order": 2, "rank": 2},
        {"id": "saudi",    "city": "makkah",   "label": "Saudi Arabia", "landmark": "Kaaba",                 "art": "kaaba",   "mega_order": 3, "rank": 3},
        {"id": "japan",    "city": "tokyo",    "label": "Japan",        "landmark": "Mount Fuji",            "art": "fuji",    "mega_order": 4, "rank": 4},
        {"id": "usa",      "city": "new-york", "label": "USA",          "landmark": "Statue of Liberty",     "art": "liberty", "mega_order": 5, "rank": 5},
    ],
    "local": [
        {"id": "karachi",   "city": "karachi",   "label": "Karachi",   "landmark": "Quaid's Mausoleum",     "art": "mazar",  "mega_order": 1, "rank": 4},
        {"id": "lahore",    "city": "lahore",    "label": "Lahore",    "landmark": "Minar-e-Pakistan",      "art": "minar",  "mega_order": 2, "rank": 2},
        {"id": "islamabad", "city": "islamabad", "label": "Islamabad", "landmark": "Faisal Masjid",         "art": "faisal", "mega_order": 3, "rank": 3},
        {"id": "swat",      "city": "swat",      "label": "Swat",      "landmark": "Swat Valley",           "art": "swat",   "mega_order": 4, "rank": 1},
        {"id": "gilgit",    "city": "gilgit",    "label": "Gilgit",    "landmark": "Rakaposhi",             "art": "gilgit", "mega_order": 5, "rank": 5},
        {"id": "naran",     "city": "naran",     "label": "Naran",     "landmark": "Lake Saif-ul-Mulook",   "art": "naran",  "mega_order": 6, "rank": 6},
    ],
}

# ---------------------------------------------------------------------------
# Transport carriers used by the fare estimator (FR2).
# ---------------------------------------------------------------------------
DOMESTIC_AIRLINES = ["PIA", "Airblue", "SereneAir", "AirSial", "Fly Jinnah"]
INTERNATIONAL_AIRLINES = {
    "dubai":    ["Emirates", "flydubai", "PIA", "Airblue"],
    "beijing":  ["China Southern (via URC)", "Air China", "PIA"],
    "makkah":   ["Saudia", "PIA", "flynas", "Airblue"],
    "tokyo":    ["Thai Airways (via BKK)", "Emirates (via DXB)", "Cathay Pacific (via HKG)"],
    "new-york": ["Qatar Airways (via DOH)", "Turkish Airlines (via IST)", "Emirates (via DXB)"],
}
BUS_OPERATORS = ["Daewoo Express", "Faisal Movers", "Skyways"]
TRAINS = ["Green Line Express", "Karakoram Express", "Tezgam"]

# ---------------------------------------------------------------------------
# Stays (FR3, FR4). type: hotel | lodge | guesthouse | camping
# price = PKR per room per night, spot_km = distance to nearest tourist spot.
# ---------------------------------------------------------------------------
def _stay(sid, name, stype, price, rating, reviews, spot, spot_km, amenities):
    return {"id": sid, "name": name, "type": stype, "price": price, "rating": rating,
            "reviews": reviews, "nearest_spot": spot, "spot_km": spot_km, "amenities": amenities}

STAYS = {
    "islamabad": [
        # Margalla View Hotel is the hotel managed on the Hotel Owner side.
        # Its nightly price and rooms left come live from TripState.
        _stay("isb-margalla", "Margalla View Hotel", "hotel", 12000, 4.4, 860, "Daman-e-Koh", 2.6, ["Mountain view", "Breakfast", "Wi-Fi"]),
        _stay("isb-serena", "Serena Hotel Islamabad", "hotel", 48000, 4.8, 2140, "Faisal Mosque", 3.1, ["Pool", "Breakfast", "Wi-Fi"]),
        _stay("isb-marriott", "Islamabad Marriott", "hotel", 42000, 4.6, 1820, "Pakistan Monument", 4.6, ["Gym", "Breakfast", "Wi-Fi"]),
        _stay("isb-hotelone", "Hotel One Blue Area", "hotel", 14500, 4.1, 640, "Daman-e-Koh", 4.0, ["Breakfast", "Wi-Fi"]),
        _stay("isb-camp", "Margalla Hills Camping Site", "camping", 4500, 4.3, 210, "Trail 3", 0.8, ["Bonfire", "Tents"]),
    ],
    "lahore": [
        _stay("lhr-serena", "Serena Hotel (LHR)", "hotel", 41000, 4.7, 1290, "Minar-e-Pakistan", 5.2, ["Pool", "Breakfast", "Wi-Fi"]),
        _stay("lhr-pc", "Pearl Continental Lahore", "hotel", 39000, 4.6, 2310, "Lahore Museum", 2.4, ["Pool", "Gym", "Wi-Fi"]),
        _stay("lhr-avari", "Avari Lahore", "hotel", 35000, 4.5, 1640, "Lahore Museum", 2.1, ["Breakfast", "Wi-Fi"]),
        _stay("lhr-backpackers", "Lahore Backpackers Hostel", "guesthouse", 3500, 4.2, 380, "Badshahi Mosque", 1.3, ["Wi-Fi", "Shared kitchen"]),
    ],
    "karachi": [
        _stay("khi-movenpick", "Mövenpick Hotel Karachi", "hotel", 38000, 4.6, 1980, "Quaid's Mausoleum", 3.0, ["Pool", "Breakfast", "Wi-Fi"]),
        _stay("khi-pc", "Pearl Continental Karachi", "hotel", 36000, 4.5, 2450, "Frere Hall", 1.2, ["Pool", "Gym", "Wi-Fi"]),
        _stay("khi-beach", "Beach Luxury Hotel", "hotel", 18000, 4.0, 720, "Port Grand", 1.5, ["Sea view", "Wi-Fi"]),
        _stay("khi-gh", "Clifton Family Guest House", "guesthouse", 8500, 4.2, 260, "Clifton Beach", 2.2, ["Family rooms", "Parking"]),
    ],
    "peshawar": [
        _stay("pew-pc", "Pearl Continental Peshawar", "hotel", 30000, 4.5, 980, "Qissa Khwani Bazaar", 2.8, ["Pool", "Breakfast", "Wi-Fi"]),
        _stay("pew-shelton", "Shelton's Rezidor", "hotel", 12000, 4.0, 310, "Peshawar Museum", 1.9, ["Breakfast", "Wi-Fi"]),
        _stay("pew-gh", "Hayatabad Guest House", "guesthouse", 6500, 4.1, 120, "Karkhano Market", 2.5, ["Parking", "Family rooms"]),
    ],
    "swat": [
        _stay("swt-serena", "Swat Serena Hotel", "hotel", 26000, 4.6, 840, "Swat Museum", 0.9, ["Garden", "Breakfast", "Wi-Fi"]),
        _stay("swt-malamjabba", "PC Malam Jabba Resort", "hotel", 32000, 4.5, 690, "Malam Jabba Ski Slope", 0.4, ["Ski access", "Heating"]),
        _stay("swt-rockcity", "Rock City Resort Fizagat", "lodge", 14000, 4.2, 410, "Fizagat Park", 0.6, ["River view", "Breakfast"]),
        _stay("swt-kalamcamp", "Kalam Riverside Camping", "camping", 4000, 4.3, 190, "Ushu Forest", 3.5, ["Bonfire", "Tents"]),
    ],
    "gilgit": [
        _stay("glt-serena", "Gilgit Serena Hotel", "hotel", 28000, 4.6, 530, "Kargah Buddha", 6.0, ["Mountain view", "Breakfast"]),
        _stay("glt-riveria", "Riveria Hotel Gilgit", "hotel", 13000, 4.2, 280, "Gilgit Suspension Bridge", 1.1, ["River view", "Wi-Fi"]),
        _stay("glt-camp", "Rakaposhi View Point Camping", "camping", 3500, 4.4, 160, "Rakaposhi View Point", 0.2, ["Tents", "Bonfire"]),
    ],
    "naran": [
        _stay("nrn-arcadian", "Arcadian Riverside Resort", "lodge", 22000, 4.5, 470, "Kunhar River", 0.1, ["River view", "Heating"]),
        _stay("nrn-ptdc", "PTDC Motel Naran", "lodge", 12000, 4.1, 520, "Lake Saif-ul-Mulook", 9.0, ["Parking", "Restaurant"]),
        _stay("nrn-camp", "Saif-ul-Mulook Lakeside Camping", "camping", 3000, 4.3, 240, "Lake Saif-ul-Mulook", 0.3, ["Tents", "Bonfire"]),
    ],
    "dubai": [
        _stay("dxb-atlantis", "Atlantis The Palm", "hotel", 210000, 4.7, 5200, "Palm Jumeirah", 0.5, ["Water park", "Beach"]),
        _stay("dxb-rove", "Rove Downtown", "hotel", 38000, 4.5, 3100, "Burj Khalifa", 0.9, ["Pool", "Wi-Fi"]),
        _stay("dxb-premier", "Premier Inn Al Jaddaf", "hotel", 22000, 4.3, 2400, "Dubai Creek", 1.6, ["Pool", "Breakfast"]),
    ],
    "beijing": [
        _stay("pek-commune", "Commune by the Great Wall", "hotel", 85000, 4.6, 980, "Great Wall (Badaling)", 1.0, ["Mountain view", "Breakfast"]),
        _stay("pek-novotel", "Novotel Beijing Peace", "hotel", 32000, 4.4, 1460, "Forbidden City", 2.0, ["Gym", "Wi-Fi"]),
        _stay("pek-hostel", "Peking Yard Hostel", "guesthouse", 9000, 4.3, 720, "Tiananmen Square", 2.6, ["Wi-Fi", "Shared kitchen"]),
    ],
    "makkah": [
        _stay("mkh-swiss", "Swissôtel Al Maqam", "hotel", 95000, 4.7, 4100, "Masjid al-Haram", 0.1, ["Haram view", "Breakfast"]),
        _stay("mkh-hilton", "Hilton Suites Makkah", "hotel", 70000, 4.6, 3300, "Masjid al-Haram", 0.2, ["Family suites", "Breakfast"]),
        _stay("mkh-elaf", "Elaf Ajyad Hotel", "hotel", 32000, 4.3, 2100, "Masjid al-Haram", 0.6, ["Shuttle", "Breakfast"]),
    ],
    "tokyo": [
        _stay("tyo-parkhyatt", "Park Hyatt Tokyo", "hotel", 160000, 4.8, 2800, "Shinjuku Gyoen", 1.2, ["City view", "Spa"]),
        _stay("tyo-apa", "APA Hotel Shinjuku", "hotel", 28000, 4.2, 4600, "Shinjuku Gyoen", 0.8, ["Wi-Fi", "Onsen bath"]),
        _stay("tyo-khaosan", "Khaosan Tokyo Origami", "guesthouse", 9000, 4.4, 1900, "Senso-ji Temple", 0.3, ["Wi-Fi", "Shared kitchen"]),
    ],
    "new-york": [
        _stay("nyc-plaza", "The Plaza", "hotel", 320000, 4.7, 3900, "Central Park", 0.1, ["Spa", "Concierge"]),
        _stay("nyc-pod", "Pod 51 Hotel", "hotel", 52000, 4.2, 5100, "Times Square", 1.4, ["Rooftop", "Wi-Fi"]),
        _stay("nyc-hi", "HI New York City Hostel", "guesthouse", 18000, 4.3, 2600, "Central Park", 0.4, ["Wi-Fi", "Shared kitchen"]),
    ],
}

# ---------------------------------------------------------------------------
# Dining discovery (FR10). price_for_two in PKR, km = distance from city centre.
# ---------------------------------------------------------------------------
def _dine(did, name, cuisine, price_for_two, rating, km, timings, must_try, reviews):
    return {"id": did, "name": name, "cuisine": cuisine, "price_for_two": price_for_two,
            "rating": rating, "km": km, "timings": timings, "must_try": must_try, "reviews": reviews}

DINING = {
    "islamabad": [
        _dine("isb-monal", "Monal Restaurant", "Pakistani", 7000, 4.5, 9.0, "12pm - 12am", "Mutton karahi", 600),
        _dine("isb-kabul", "Kabul Restaurant", "Afghan", 3000, 4.4, 2.1, "12pm - 11pm", "Kabuli pulao", 445),
        _dine("isb-burning", "Burning Brownie", "Cafe", 2500, 4.3, 3.0, "9am - 11pm", "Brownie shake", 928),
    ],
    "lahore": [
        _dine("lhr-andaaz", "Andaaz Restaurant", "Pakistani", 8000, 4.6, 1.2, "1pm - 1am", "Badshahi view dinner", 449),
        _dine("lhr-butt", "Butt Karahi", "Pakistani", 3500, 4.5, 3.4, "12pm - 2am", "Chicken karahi", 1267),
        _dine("lhr-cuckoo", "Cuckoo's Den", "Pakistani", 6000, 4.3, 1.0, "12pm - 12am", "Rooftop BBQ", 206),
    ],
    "karachi": [
        # Ali's Kitchen is the restaurant managed on the Restaurant Owner side.
        # Its live menu prices, promotions and offers come from TripState.
        _dine("khi-alis", "Ali's Kitchen", "Pakistani & Chinese", 1600, 4.4, 3.2, "Hours vary by day", "Chicken Biryani", 48),
        _dine("khi-kolachi", "Kolachi", "Seafood", 8000, 4.6, 7.5, "12pm - 1am", "Grilled prawns", 208),
        _dine("khi-burns", "Burns Road Food Street", "Street food", 1500, 4.4, 2.0, "6pm - 3am", "Nihari", 1629),
        _dine("khi-xanders", "Xander's", "Cafe", 4000, 4.3, 5.1, "9am - 12am", "Eggs Benedict", 182),
    ],
    "peshawar": [
        _dine("pew-charsi", "Charsi Tikka", "Pakistani", 2500, 4.6, 1.5, "1pm - 12am", "Namkeen tikka", 1174),
        _dine("pew-namakmandi", "Namak Mandi Karahi", "Pakistani", 3000, 4.5, 1.8, "12pm - 1am", "Lamb karahi", 146),
    ],
    "swat": [
        _dine("swt-trout", "Madyan Trout House", "Pakistani", 3500, 4.4, 4.0, "11am - 10pm", "Fried trout", 943),
        _dine("swt-swatchef", "Swat Chef", "Pakistani", 2500, 4.2, 1.2, "12pm - 11pm", "Chapli kebab", 495),
    ],
    "gilgit": [
        _dine("glt-madinah", "Madina Hotel Cafe", "Pakistani", 2000, 4.3, 1.0, "8am - 10pm", "Chapshoro", 1787),
        _dine("glt-cafe", "Cafe de Hunza (Gilgit)", "Cafe", 2200, 4.5, 1.4, "9am - 10pm", "Walnut cake", 431),
    ],
    "naran": [
        _dine("nrn-riverside", "Riverside Trout BBQ", "Pakistani", 3000, 4.2, 0.3, "12pm - 11pm", "Trout BBQ", 1363),
        _dine("nrn-dhaba", "Naran Bazaar Dhaba", "Street food", 1200, 4.0, 0.2, "7am - 11pm", "Paratha & chai", 677),
    ],
    "dubai": [
        _dine("dxb-ravi", "Ravi Restaurant", "Pakistani", 6000, 4.4, 4.0, "5am - 3am", "Daal & naan", 1282),
        _dine("dxb-atmos", "At.mosphere (Burj Khalifa)", "Fine dining", 90000, 4.6, 0.0, "12pm - 1am", "Tasting menu", 600),
    ],
    "beijing": [
        _dine("pek-dadong", "Da Dong Roast Duck", "Chinese", 22000, 4.6, 2.5, "11am - 10pm", "Peking duck", 1501),
        _dine("pek-halal", "Niujie Halal Snacks", "Halal Chinese", 5000, 4.4, 3.2, "7am - 9pm", "Lamb skewers", 1700),
    ],
    "makkah": [
        _dine("mkh-albaik", "AlBaik", "Fast food", 4000, 4.6, 0.4, "Open 24 hours", "Broast chicken", 699),
        _dine("mkh-tazaj", "Tazaj", "Arabian", 6500, 4.3, 1.1, "11am - 2am", "Chicken mandi", 223),
    ],
    "tokyo": [
        _dine("tyo-ichiran", "Ichiran Shibuya", "Japanese", 9000, 4.4, 1.0, "Open 24 hours", "Tonkotsu ramen", 631),
        _dine("tyo-halal", "Halal Wagyu Yakiniku Panga", "Halal Japanese", 30000, 4.5, 2.2, "11am - 10pm", "Wagyu yakiniku", 1499),
    ],
    "new-york": [
        _dine("nyc-halalguys", "The Halal Guys", "Street food", 7000, 4.4, 1.0, "10am - 4am", "Chicken over rice", 1556),
        _dine("nyc-katz", "Katz's Delicatessen", "American", 15000, 4.5, 4.0, "8am - 10:45pm", "Pastrami sandwich", 621),
    ],
}

# ---------------------------------------------------------------------------
# Sightseeing spots with user reviews (FR8). fee = entry fee per adult in PKR.
# ---------------------------------------------------------------------------
def _sight(sid, name, category, fee, best_time, rating, reviews):
    return {"id": sid, "name": name, "category": category, "fee": fee, "best_time": best_time,
            "rating": rating, "reviews": [{"user": u, "stars": s, "text": t} for u, s, t in reviews]}

SIGHTS = {
    "islamabad": [
        _sight("isb-faisal", "Faisal Mosque", "Religious", 0, "Evening", 4.9, [("Ayesha K.", 5, "Breathtaking at sunset, very family friendly."), ("Bilal R.", 5, "Dress modestly; shoes kept at entrance.")]),
        _sight("isb-damanekoh", "Daman-e-Koh", "Viewpoint", 0, "Sunset", 4.6, [("Sana M.", 5, "Whole city view, monkeys everywhere!"), ("Omar F.", 4, "Parking gets busy on weekends.")]),
        _sight("isb-monument", "Pakistan Monument", "Heritage", 500, "Afternoon", 4.6, [("Hira T.", 5, "Museum is great for kids."), ("Zain A.", 4, "Go early to avoid heat.")]),
    ],
    "lahore": [
        _sight("lhr-minar", "Minar-e-Pakistan", "Heritage", 100, "Evening", 4.7, [("Usman J.", 5, "Must visit, lift to the top is worth it."), ("Maria L.", 4, "Crowded on Sundays.")]),
        _sight("lhr-badshahi", "Badshahi Mosque", "Religious", 0, "Morning", 4.9, [("Fatima Z.", 5, "Stunning Mughal architecture."), ("Ali H.", 5, "Combine with Lahore Fort next door.")]),
        _sight("lhr-fort", "Lahore Fort", "Heritage", 500, "Morning", 4.7, [("Noor S.", 5, "Sheesh Mahal is unforgettable."), ("Hamid K.", 4, "Hire a guide for the history.")]),
    ],
    "karachi": [
        _sight("khi-mazar", "Quaid's Mausoleum", "Heritage", 0, "Afternoon", 4.8, [("Raza P.", 5, "Change of guards ceremony is a highlight."), ("Mehwish D.", 5, "Peaceful and very well kept.")]),
        _sight("khi-clifton", "Clifton Beach", "Beach", 0, "Sunset", 4.2, [("Daniyal Q.", 4, "Camel rides kids love."), ("Areeba N.", 4, "Avoid during monsoon tides.")]),
        _sight("khi-mohatta", "Mohatta Palace", "Museum", 300, "Morning", 4.5, [("Kiran B.", 5, "Beautiful pink stone palace.")]),
    ],
    "peshawar": [
        _sight("pew-qissa", "Qissa Khwani Bazaar", "Market", 0, "Morning", 4.5, [("Shahid G.", 5, "Try the kehwa and dry fruits.")]),
        _sight("pew-museum", "Peshawar Museum", "Museum", 300, "Afternoon", 4.6, [("Laila W.", 5, "Amazing Gandhara collection.")]),
        _sight("pew-mahabat", "Masjid Mahabat Khan", "Religious", 0, "Morning", 4.7, [("Asad U.", 5, "Beautiful frescoes inside.")]),
    ],
    "swat": [
        _sight("swt-malamjabba", "Malam Jabba", "Mountain", 1500, "Winter", 4.6, [("Rida Y.", 5, "Skiing and chairlift are superb."), ("Talha I.", 4, "Road is narrow, drive carefully.")]),
        _sight("swt-kalam", "Kalam Valley", "Nature", 0, "Summer", 4.7, [("Zoya E.", 5, "Ushu forest is magical.")]),
        _sight("swt-mahodand", "Mahodand Lake", "Lake", 0, "Summer", 4.8, [("Faraz V.", 5, "Jeep ride needed, totally worth it.")]),
    ],
    "gilgit": [
        _sight("glt-rakaposhi", "Rakaposhi View Point", "Viewpoint", 0, "Morning", 4.8, [("Maham C.", 5, "Glacier view while having tea!")]),
        _sight("glt-kargah", "Kargah Buddha", "Heritage", 0, "Afternoon", 4.4, [("Imran O.", 4, "Short hike, ancient carving.")]),
        _sight("glt-naltar", "Naltar Valley", "Nature", 500, "Summer", 4.8, [("Hania P.", 5, "Colourful lakes, need a jeep.")]),
    ],
    "naran": [
        _sight("nrn-saif", "Lake Saif-ul-Mulook", "Lake", 0, "Summer", 4.8, [("Saad W.", 5, "Fairytale lake, go early morning."), ("Iqra M.", 4, "Jeep fare is negotiable.")]),
        _sight("nrn-babusar", "Babusar Top", "Mountain", 0, "Summer", 4.7, [("Junaid K.", 5, "Cold even in July, carry jackets.")]),
        _sight("nrn-lalazar", "Lalazar Meadows", "Nature", 0, "Summer", 4.5, [("Anum R.", 4, "Great picnic spot for families.")]),
    ],
    "dubai": [
        _sight("dxb-burj", "Burj Khalifa", "Landmark", 15000, "Sunset", 4.8, [("Hassan T.", 5, "Book the sunset slot in advance.")]),
        _sight("dxb-creek", "Dubai Creek & Abra Ride", "Heritage", 300, "Evening", 4.6, [("Sadia A.", 5, "Cheapest and best ride in Dubai.")]),
        _sight("dxb-desert", "Desert Safari", "Adventure", 18000, "Afternoon", 4.6, [("Kamran S.", 5, "Dune bashing plus BBQ dinner.")]),
    ],
    "beijing": [
        _sight("pek-wall", "Great Wall (Mutianyu)", "Landmark", 9000, "Morning", 4.9, [("Ahmed N.", 5, "Less crowded than Badaling.")]),
        _sight("pek-forbidden", "Forbidden City", "Heritage", 4000, "Morning", 4.8, [("Rabia J.", 5, "Book tickets online, passport needed.")]),
        _sight("pek-niujie", "Niujie Mosque", "Religious", 0, "Afternoon", 4.6, [("Yasir B.", 5, "Over 1000 years old, beautiful.")]),
    ],
    "makkah": [
        _sight("mkh-haram", "Masjid al-Haram", "Religious", 0, "Night", 5.0, [("Saima F.", 5, "Late night tawaf is calmer.")]),
        _sight("mkh-jabalnoor", "Jabal al-Nour", "Heritage", 0, "Early morning", 4.8, [("Tariq M.", 5, "Steep climb, start before sunrise.")]),
        _sight("mkh-museum", "Makkah Museum", "Museum", 0, "Afternoon", 4.5, [("Nida K.", 4, "Good history of the Haram.")]),
    ],
    "tokyo": [
        _sight("tyo-fuji", "Mount Fuji (day trip)", "Mountain", 12000, "Morning", 4.8, [("Kashif L.", 5, "Clear mornings give the best view.")]),
        _sight("tyo-sensoji", "Senso-ji Temple", "Heritage", 0, "Morning", 4.7, [("Amna G.", 5, "Nakamise street snacks are great.")]),
        _sight("tyo-shibuya", "Shibuya Crossing", "Landmark", 0, "Night", 4.6, [("Fahad R.", 4, "Watch from the Starbucks upstairs.")]),
    ],
    "new-york": [
        _sight("nyc-liberty", "Statue of Liberty", "Landmark", 7000, "Morning", 4.7, [("Mahnoor Q.", 5, "Ferry views of Manhattan are amazing.")]),
        _sight("nyc-centralpark", "Central Park", "Nature", 0, "Afternoon", 4.8, [("Ibrahim S.", 5, "Rent bikes, perfect for families.")]),
        _sight("nyc-met", "The Met Museum", "Museum", 8000, "Morning", 4.8, [("Erum H.", 5, "Plan a full day, it's huge.")]),
    ],
}

# ---------------------------------------------------------------------------
# Default user profile (FR9). The prototype password is shown on the
# Change Password panel so testers can try the flow.
# ---------------------------------------------------------------------------
DEFAULT_PROFILE = {
    "name": "Ayesha Khan",
    "email": "ayesha.khan@example.com",
    "phone": "0300-1234567",
    "password": "travel123",
    "member_since": "2026",
}


def all_stays():
    """Flat lookup of every stay by id."""
    return {s["id"]: dict(s, city=c) for c, items in STAYS.items() for s in items}


def all_dining():
    return {d["id"]: dict(d, city=c) for c, items in DINING.items() for d in items}


def all_sights():
    return {s["id"]: dict(s, city=c) for c, items in SIGHTS.items() for s in items}


def trending_by_id():
    return {d["id"]: dict(d, region=r) for r, items in TRENDING.items() for d in items}


# ===========================================================================
# Restaurant Owner (Vendor) data — Ali's Kitchen, Karachi
# Taken from the "Clean Restaurant" and "Menu Mgmt" sketches.
# ===========================================================================
RESTAURANT_PROFILE = {
    "id": "khi-alis",            # same id as the Dining listing travellers see
    "owner": "Ali",
    "name": "Ali's Kitchen",
    "area": "Clifton",
    "city": "karachi",
    "cuisine": "Pakistani & Chinese",
    "phone": "021-35871234",
    "whatsapp": "0321-1112233",  # owner's mobile: booking + cancellation messages (notifier.py)
    "email": "ali@aliskitchen.pk",
}

WEEK_DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

# Day-by-day hours (24h strings). "00:00" as a closing time means midnight (12am).
# Mon/Tue/Wed/Sat follow the Menu Mgmt sketch; Thu, Fri and Sun were not on the
# paper, so they follow the Dashboard sketch (weekdays 9am-5pm, weekends 8am-12am).
OPERATING_HOURS = [
    {"day": "Monday",    "open": "09:00", "close": "17:00", "closed": False},
    {"day": "Tuesday",   "open": "10:00", "close": "17:00", "closed": False},
    {"day": "Wednesday", "open": "11:00", "close": "17:00", "closed": False},
    {"day": "Thursday",  "open": "09:00", "close": "17:00", "closed": False},
    {"day": "Friday",    "open": "09:00", "close": "17:00", "closed": False},
    {"day": "Saturday",  "open": "09:00", "close": "00:00", "closed": False},
    {"day": "Sunday",    "open": "08:00", "close": "00:00", "closed": False},
]

# Recent orders: bills add up from the menu prices below.
RECENT_ORDERS = [
    {"id": "234", "time": "12:40", "status": "Completed", "bill": 1000,
     "items": [{"qty": 1, "name": "Chk Biryani", "price": 300}, {"qty": 2, "name": "Shake", "price": 350}]},
    {"id": "367", "time": "13:05", "status": "Preparing", "bill": 750,
     "items": [{"qty": 1, "name": "Cold drink", "price": 150}, {"qty": 2, "name": "Kebab", "price": 300}]},
    {"id": "109", "time": "13:20", "status": "Cancelled", "bill": 400,
     "items": [{"qty": 1, "name": "Manchurian (Double)", "price": 400}]},
]

# Popular dishes link to a menu item so promoting one updates the menu too.
POPULAR_DISHES = [
    {"id": "biryani", "name": "Chicken Biryani", "short": "Biryani", "icon": "biryani", "item_id": "rice-biryani", "orders_week": 128},
    {"id": "fish", "name": "Fish Fry", "short": "Fish", "icon": "fish", "item_id": "grill-fish", "orders_week": 74},
    {"id": "kebab", "name": "Steamy Kebab", "short": "Steamy Kebab", "icon": "kebab", "item_id": "grill-kebab", "orders_week": 66},
]

# Bookings: "date" is filled with today's date when the state is created.
CURRENT_BOOKINGS = [
    {"id": "bk-1", "name": "Ali", "party": 2, "phone": "+92 316 2345678", "time": "08:00", "status": "Pending", "source": "Phone"},
    {"id": "bk-2", "name": "Subhan", "party": 3, "phone": "0387-6543210", "time": "12:00", "status": "Pending", "source": "Phone"},
    {"id": "bk-3", "name": "Rida", "party": 2, "phone": "0321-1112233", "time": "13:00", "status": "Pending", "source": "App"},
]


def _item(iid, name, tiers):
    return {"id": iid, "name": name, "available": True,
            "tiers": [{"label": label, "price": price} for label, price in tiers]}


# Menu sections. "more": True sections stay hidden until "More" is tapped.
MENU = [
    {"id": "starters", "group": "", "name": "Starters", "columns": ["Single", "Family"], "more": False, "items": [
        _item("st-soup", "Chicken corn soup", [("Single", 250), ("Family", 570)]),
        _item("st-dynamite", "Dynamite chicken", [("6 Pcs", 240), ("12 Pcs", 450)]),
    ]},
    {"id": "rice", "group": "Main course", "name": "Rice", "columns": ["Single", "Double", "Family"], "more": False, "items": [
        _item("rice-biryani", "Biryani", [("Single", 300), ("Double", 450), ("Family", 1000)]),
        _item("rice-egg", "Egg Fried", [("Single", 200), ("Double", 350), ("Family", 780)]),
    ]},
    {"id": "gravy", "group": "Main course", "name": "Gravy", "columns": ["Single", "Double", "Family"], "more": False, "items": [
        _item("gravy-manchurian", "Manchurian", [("Single", 300), ("Double", 400), ("Family", 700)]),
        _item("gravy-drychilly", "Dry chilly", [("Single", 350), ("Double", 500), ("Family", 750)]),
    ]},
    {"id": "grill", "group": "Main course", "name": "Fish & Grill", "columns": ["Single", "Double / Family"], "more": True, "items": [
        _item("grill-fish", "Fish Fry", [("Single", 450), ("Family", 1200)]),
        _item("grill-kebab", "Steamy Kebab", [("Single", 300), ("Double", 550)]),
    ]},
    {"id": "drinks", "group": "", "name": "Beverages", "columns": ["Regular", "Large"], "more": True, "items": [
        _item("drink-cold", "Cold drink", [("Regular", 150), ("1.5 L", 300)]),
        _item("drink-shake", "Shake", [("Single", 350)]),
    ]},
]


# ===========================================================================
# Hotel Owner data — Margalla View Hotel, Islamabad
# Taken from the "Hotel Owner Dashboard" sketch (24 rooms, 18 occupied = 75%).
# The sketch shows $ rates; the app is PKR-based, so $120 / $180 / $260 became
# PKR 12,000 / 18,000 / 26,000 and the +/- $10 steps became PKR 500.
# ===========================================================================
HOTEL_PROFILE = {
    "id": "isb-margalla",        # same id as the Stays listing travellers see
    "name": "Margalla View Hotel",
    "owner": "Sana Malik",
    "area": "F-7",
    "city": "islamabad",
    "phone": "051-2654321",
    "whatsapp": "0333-5550101",  # owner's mobile: booking + cancellation messages (notifier.py)
    "email": "owner@margallaview.pk",
}

ROOM_TYPES = [
    {"id": "standard", "name": "Standard", "short": "Std", "base_rate": 12000},
    {"id": "deluxe", "name": "Deluxe", "short": "Dlx", "base_rate": 18000},
    {"id": "suite", "name": "Suite", "short": "Ste", "base_rate": 26000},
]
RATE_STEP = 500

_STANDARD = [101, 102, 104, 107, 108, 109, 110, 111, 112, 113]
_DELUXE = [103, 105, 106, 114, 115, 116, 117, 118]
_SUITE = [119, 120, 121, 122, 123, 124]
_AVAILABLE_TODAY = {101, 104, 108, 115, 119, 122}       # 6 free -> 18 of 24 occupied
_BOOKED_ONLINE = {105, 110, 116, 120}                   # booked through the app

# status: available | booked | booked_online | held (pending booking) | closed
HOTEL_ROOMS = sorted(
    [{"number": n, "type": t,
      "status": "available" if n in _AVAILABLE_TODAY else ("booked_online" if n in _BOOKED_ONLINE
                                                            else ("held" if n == 102 else "booked"))}
     for t, nums in (("standard", _STANDARD), ("deluxe", _DELUXE), ("suite", _SUITE)) for n in nums],
    key=lambda r: r["number"])

# Incoming bookings. offsets are days from today (filled in when state is created).
# Zaid's room 102 is already shown as booked on the sketch, so it starts as "held".
HOTEL_BOOKINGS = [
    {"id": "hb-1", "guest": "Zaid", "room": 102, "type": "standard", "start_offset": 0, "nights": 1,
     "phone": "0300-5551234", "status": "Pending", "source": "Online"},
    {"id": "hb-2", "guest": "Rizwan", "room": 104, "type": "standard", "start_offset": 2, "nights": 2,
     "phone": "0333-4442211", "status": "Pending", "source": "Online"},
    {"id": "hb-3", "guest": "Usman", "room": 112, "type": "standard", "start_offset": 1, "nights": 2,
     "phone": "0345-7788990", "status": "Pending", "source": "Phone"},
]


# ===========================================================================
# Recommender features for the Trending Destinations cards
# tags            -> content features (cosine similarity with the user's history)
# peak_months     -> seasonal fit (northern valleys in summer, cities in winter)
# family_score    -> 0..1, how well it suits children under 10
# avg_daily_cost  -> rough PKR per person per day on the ground
# ===========================================================================
DESTINATION_FEATURES = {
    "dubai":     {"tags": ["city", "shopping", "modern", "desert", "luxury"],     "peak_months": [11, 12, 1, 2, 3],      "family_score": 0.9, "avg_daily_cost": 45000},
    "china":     {"tags": ["heritage", "history", "city", "culture"],              "peak_months": [4, 5, 9, 10],          "family_score": 0.6, "avg_daily_cost": 30000},
    "saudi":     {"tags": ["religious", "pilgrimage", "heritage"],                 "peak_months": [10, 11, 12, 1, 2, 3],  "family_score": 0.7, "avg_daily_cost": 35000},
    "japan":     {"tags": ["culture", "nature", "city", "modern"],                 "peak_months": [3, 4, 10, 11],         "family_score": 0.7, "avg_daily_cost": 55000},
    "usa":       {"tags": ["city", "modern", "shopping", "museum"],                "peak_months": [5, 6, 9, 10],          "family_score": 0.7, "avg_daily_cost": 70000},
    "karachi":   {"tags": ["city", "beach", "food", "heritage"],                   "peak_months": [11, 12, 1, 2],         "family_score": 0.7, "avg_daily_cost": 12000},
    "lahore":    {"tags": ["heritage", "food", "culture", "history"],              "peak_months": [10, 11, 12, 1, 2, 3],  "family_score": 0.8, "avg_daily_cost": 10000},
    "islamabad": {"tags": ["nature", "religious", "city", "hiking"],               "peak_months": [3, 4, 10, 11],         "family_score": 0.9, "avg_daily_cost": 12000},
    "swat":      {"tags": ["mountains", "nature", "snow", "adventure"],            "peak_months": [5, 6, 7, 8, 9],        "family_score": 0.8, "avg_daily_cost": 9000},
    "gilgit":    {"tags": ["mountains", "adventure", "nature", "trekking"],        "peak_months": [5, 6, 7, 8, 9],        "family_score": 0.5, "avg_daily_cost": 9000},
    "naran":     {"tags": ["mountains", "lake", "nature", "adventure"],            "peak_months": [6, 7, 8, 9],           "family_score": 0.6, "avg_daily_cost": 8000},
}

# Synthetic past itineraries of other travellers (which trending destinations
# they saved together). Feeds item-to-item collaborative filtering, e.g.
# "travellers who added Islamabad also added Naran".
PAST_ITINERARIES = [
    ["islamabad", "naran"], ["islamabad", "naran", "gilgit"], ["islamabad", "swat"], ["lahore", "islamabad"],
    ["lahore", "karachi"], ["swat", "naran"], ["gilgit", "naran"], ["dubai", "saudi"], ["dubai", "karachi"],
    ["japan", "china"], ["usa", "dubai"], ["lahore", "islamabad", "swat"], ["saudi", "lahore"],
    ["islamabad", "gilgit"], ["karachi", "dubai"], ["china", "dubai"], ["swat", "islamabad", "lahore"],
    ["naran", "swat", "gilgit"], ["lahore", "dubai"], ["japan", "usa"],
]


# ===========================================================================
# Coordinates for stays and sightseeing spots (FR4 "nearest tourist spot").
# Approximate real locations, so a traveller can pick ANY tourist spot in the
# city and every stay is measured against it. Restaurants are not needed here.
# ===========================================================================
STAY_COORDS = {
    "isb-margalla": (33.7215, 73.0560), "isb-serena": (33.7186, 73.1005), "isb-marriott": (33.7268, 73.0923),
    "isb-hotelone": (33.7106, 73.0610), "isb-camp": (33.7465, 73.0705),
    "lhr-serena": (31.5560, 74.3420), "lhr-pc": (31.5528, 74.3366), "lhr-avari": (31.5565, 74.3310),
    "lhr-backpackers": (31.5800, 74.3150),
    "khi-movenpick": (24.8487, 67.0283), "khi-pc": (24.8452, 67.0262), "khi-beach": (24.8481, 66.9925),
    "khi-gh": (24.8138, 67.0300),
    "pew-pc": (34.0070, 71.5370), "pew-shelton": (34.0010, 71.5450), "pew-gh": (33.9950, 71.4400),
    "swt-serena": (34.7480, 72.3570), "swt-malamjabba": (34.7990, 72.5720), "swt-rockcity": (34.7680, 72.3700),
    "swt-kalamcamp": (35.4860, 72.5800),
    "glt-serena": (35.9180, 74.3400), "glt-riveria": (35.9190, 74.3080), "glt-camp": (36.2140, 74.5100),
    "nrn-arcadian": (34.9040, 73.6470), "nrn-ptdc": (34.9090, 73.6520), "nrn-camp": (34.8780, 73.6940),
    "dxb-atlantis": (25.1304, 55.1171), "dxb-rove": (25.1900, 55.2770), "dxb-premier": (25.2210, 55.3330),
    "pek-commune": (40.3560, 116.0080), "pek-novotel": (39.9130, 116.4120), "pek-hostel": (39.9300, 116.4000),
    "mkh-swiss": (21.4215, 39.8255), "mkh-hilton": (21.4205, 39.8265), "mkh-elaf": (21.4180, 39.8230),
    "tyo-parkhyatt": (35.6856, 139.6907), "tyo-apa": (35.6930, 139.7030), "tyo-khaosan": (35.7100, 139.7960),
    "nyc-plaza": (40.7646, -73.9743), "nyc-pod": (40.7563, -73.9700), "nyc-hi": (40.7990, -73.9667),
}

SIGHT_COORDS = {
    "isb-faisal": (33.7299, 73.0372), "isb-damanekoh": (33.7395, 73.0597), "isb-monument": (33.6936, 73.0686),
    "lhr-minar": (31.5925, 74.3095), "lhr-badshahi": (31.5880, 74.3100), "lhr-fort": (31.5880, 74.3150),
    "khi-mazar": (24.8754, 67.0405), "khi-clifton": (24.7963, 67.0352), "khi-mohatta": (24.8131, 67.0329),
    "pew-qissa": (34.0080, 71.5760), "pew-museum": (34.0040, 71.5530), "pew-mahabat": (34.0090, 71.5770),
    "swt-malamjabba": (34.8000, 72.5740), "swt-kalam": (35.4890, 72.5850), "swt-mahodand": (35.7530, 72.6460),
    "glt-rakaposhi": (36.2140, 74.5120), "glt-kargah": (35.9050, 74.2610), "glt-naltar": (36.1600, 74.1800),
    "nrn-saif": (34.8770, 73.6930), "nrn-babusar": (35.1500, 74.0400), "nrn-lalazar": (34.9450, 73.7200),
    "dxb-burj": (25.1972, 55.2744), "dxb-creek": (25.2640, 55.2990), "dxb-desert": (25.0000, 55.5500),
    "pek-wall": (40.4319, 116.5704), "pek-forbidden": (39.9163, 116.3972), "pek-niujie": (39.8840, 116.3600),
    "mkh-haram": (21.4225, 39.8262), "mkh-jabalnoor": (21.4575, 39.8592), "mkh-museum": (21.4440, 39.8170),
    "tyo-fuji": (35.3606, 138.7274), "tyo-sensoji": (35.7148, 139.7967), "tyo-shibuya": (35.6595, 139.7005),
    "nyc-liberty": (40.6892, -74.0445), "nyc-centralpark": (40.7812, -73.9665), "nyc-met": (40.7794, -73.9632),
}

# Amenities that make a stay suitable for children (FR3 party fit).
FAMILY_AMENITIES = {"Family rooms", "Family suites", "Pool", "Breakfast", "Garden", "Water park", "Beach"}


# ===========================================================================
# Reviews for accommodation and restaurants
# Each listing has a total review count ("reviews" on the stay / dining row)
# and a rating. reviews.py builds a handful of written reviews per listing from
# the phrase pools below (deterministic, seeded by listing id) so every card
# has something to read. The two partner listings get hand-written reviews so
# the owner dashboards have realistic ones to reply to.
# ===========================================================================
TRIP_TYPES = ["Family", "Couple", "Solo", "Friends", "Business"]

REVIEWER_NAMES = [
    "Ayesha K.", "Bilal R.", "Sana M.", "Omar F.", "Hira T.", "Zain A.", "Fatima Z.", "Usman J.", "Maria L.",
    "Noor S.", "Hamid K.", "Raza P.", "Mehwish D.", "Daniyal Q.", "Areeba N.", "Kiran B.", "Shahid G.", "Laila W.",
    "Asad U.", "Rida Y.", "Talha I.", "Zoya E.", "Faraz V.", "Maham C.", "Imran O.", "Hania P.", "Saad W.",
    "Iqra M.", "Junaid K.", "Anum R.", "Hassan T.", "Sadia A.", "Kamran S.", "Ahmed N.", "Rabia J.", "Yasir B.",
]

STAY_ASPECTS = ["Cleanliness", "Location", "Value", "Staff"]
DINING_ASPECTS = ["Food", "Service", "Value", "Ambience"]

REVIEW_PHRASES = {
    "stay": {
        "open": {5: ["Loved our stay.", "Would book again without thinking.", "Exceeded what we expected."],
                 4: ["Good stay overall.", "Comfortable and well run.", "Solid choice for the price."],
                 3: ["It was okay.", "Mixed experience.", "Fine for a night or two."],
                 2: ["Not great, sadly.", "Below what the photos promise."]},
        "near": ["Only {spot_km} km from {nearest_spot}, so sightseeing was easy.",
                 "We walked to {nearest_spot} every morning."],
        "far": ["{nearest_spot} is {spot_km} km away, so plan for a ride.",
                "Location is a bit out of the way ({spot_km} km to {nearest_spot})."],
        "amenity": ["The {amenity} was a highlight.", "Make sure to use the {amenity}."],
        "type": {"hotel": ["Rooms were spotless and the beds comfortable.", "Front desk sorted our late check-in quickly."],
                 "lodge": ["Cosy rooms with proper heating at night.", "Felt homely, staff cooked fresh meals."],
                 "guesthouse": ["Simple rooms but very clean.", "Host gave great local tips."],
                 "camping": ["Tents were clean but nights get cold, bring a jacket.", "Bonfire under the stars was magical."]},
        "Family": ["Kids loved it and staff added an extra mattress for free.", "Safe and comfortable for our parents and children."],
        "Couple": ["Quiet and romantic, perfect for the two of us."],
        "Solo": ["Felt safe as a solo traveller."],
        "Friends": ["Great base for a group trip."],
        "Business": ["Wi-Fi was fast enough for video calls."],
        "bad": ["Hot water ran out in the morning.", "Check-in took 40 minutes.", "Room was smaller than the photos.",
                "Wi-Fi was patchy in our room."],
    },
    "dining": {
        "open": {5: ["Fantastic meal.", "Best food of our whole trip.", "Absolutely worth the visit."],
                 4: ["Very good food.", "Tasty and good value.", "Enjoyed it a lot."],
                 3: ["Decent, nothing special.", "Average experience."],
                 2: ["Disappointing visit.", "Not worth the hype."]},
        "dish": ["The {must_try} is a must, exactly as good as people say.", "Order the {must_try}, you won't regret it."],
        "price": ["About {per_head} per head, {value}."],
        "Family": ["Family seating was comfortable and they had smaller portions for kids.", "Good for families, staff were patient with our kids."],
        "Couple": ["Nice place for a dinner for two."],
        "Solo": ["Quick service even when eating alone."],
        "Friends": ["Big tables, great for a group."],
        "Business": ["Quiet enough for a work lunch."],
        "bad": ["Service was slow on a Friday night.", "A bit too oily for us.", "Had to wait 30 minutes for a table.",
                "Portions were smaller than expected."],
    },
}

# Hand-written reviews for the partner listings managed on the owner side.
# days_ago is turned into a date when the review list is built.
PARTNER_REVIEWS = {
    "isb-margalla": [
        {"id": "rv-mv-1", "user": "Hira T.", "stars": 5, "trip_type": "Family", "days_ago": 3,
         "text": "Woke up to the Margalla hills from our window. Staff set up a cot for our daughter and breakfast was fresh and hot."},
        {"id": "rv-mv-2", "user": "Kamran S.", "stars": 4, "trip_type": "Business", "days_ago": 9,
         "text": "Clean rooms, quick check-in and close to Daman-e-Koh. Wi-Fi dropped a couple of times in the evening."},
        {"id": "rv-mv-3", "user": "Rabia J.", "stars": 3, "trip_type": "Couple", "days_ago": 16,
         "text": "Good location in F-7 but the room facing the road was noisy. Ask for a hill-facing room."},
        {"id": "rv-mv-4", "user": "Yasir B.", "stars": 5, "trip_type": "Friends", "days_ago": 41,
         "text": "Great value for Islamabad. We hiked Trail 3 every morning and the staff packed us breakfast boxes."},
    ],
    "khi-alis": [
        {"id": "rv-ak-1", "user": "Mehwish D.", "stars": 5, "trip_type": "Family", "days_ago": 2,
         "text": "The chicken biryani is the real deal, and the family portion fed all five of us. Kids loved the Manchurian."},
        {"id": "rv-ak-2", "user": "Daniyal Q.", "stars": 4, "trip_type": "Friends", "days_ago": 6,
         "text": "Steamy kebab and fish fry were excellent. Took a while to get a table on Saturday night."},
        {"id": "rv-ak-3", "user": "Areeba N.", "stars": 2, "trip_type": "Couple", "days_ago": 12,
         "text": "Dry chilly was too oily and our order came 40 minutes late."},
        {"id": "rv-ak-4", "user": "Raza P.", "stars": 5, "trip_type": "Solo", "days_ago": 30,
         "text": "Honest prices for Clifton. Biryani plus a shake for under 700 rupees."},
    ],
}

# Owner replies that already exist when the prototype starts.
SEED_OWNER_REPLIES = {
    "rv-mv-3": {"text": "Thank you Rabia. We've moved road-facing rooms to double glazing this month; next time we'll reserve a hill-facing room for you.",
                "days_ago": 15},
    "rv-ak-2": {"text": "Thanks Daniyal! You can now book a table in the app so you won't have to wait on weekends.", "days_ago": 5},
}
