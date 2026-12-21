from intake import extract_listing

def test_full_listing():
    l = extract_listing("2 BHK flat in Hinjewadi, 850 sqft, ₹72 lakh. "
                        "MahaRERA P52100012345. Call 9876543210")
    assert l.price_inr == 7_200_000 and l.bhk == 2 and l.area_sqft == 850
    assert l.rera_number == "P52100012345" and l.phone == "9876543210"
    assert l.missing_fields() == []

def test_crore_price():
    assert extract_listing("3BHK 1200 sqft at 1.25 Cr").price_inr == 12_500_000

def test_missing_fields_reported_not_invented():
    l = extract_listing("Nice flat, call for price")
    assert l.price_inr is None and "price_inr" in l.missing_fields()

if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn(); print(f"PASS {name}")
    print("All intake tests passed.")
