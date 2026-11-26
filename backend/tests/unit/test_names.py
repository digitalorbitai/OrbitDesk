"""Latin spelling of Devanagari names.

The spellings below are the output the rules are meant to give for common Hindi, Marathi, Punjabi
and Urdu-origin names. A name can be written in Latin in several valid ways, so these tests pin the
chosen convention (short vowels, "sh" for श, "ch" for च, ...) rather than prove a single truth.
"""

import random

import pytest

from app.domain.names import LatinName, devanagari_to_latin, to_latin_name

COMMON_NAMES = {
    # first names, male
    "राहुल": "Rahul", "अमित": "Amit", "अनिल": "Anil", "सुनील": "Sunil", "विजय": "Vijay",
    "संजय": "Sanjay", "अजय": "Ajay", "रमेश": "Ramesh", "सुरेश": "Suresh", "महेश": "Mahesh",
    "दिनेश": "Dinesh", "राजेश": "Rajesh", "मनोज": "Manoj", "प्रमोद": "Pramod", "अशोक": "Ashok",
    "आलोक": "Alok", "अरुण": "Arun", "वरुण": "Varun", "गौरव": "Gaurav", "सौरभ": "Saurabh",
    "अभिषेक": "Abhishek", "आदित्य": "Aditya", "आर्यन": "Aryan", "रोहित": "Rohit", "मोहित": "Mohit",
    "सचिन": "Sachin", "नितिन": "Nitin", "कुणाल": "Kunal", "विवेक": "Vivek", "विकास": "Vikas",
    "विनोद": "Vinod", "प्रकाश": "Prakash", "सुभाष": "Subhash", "सतीश": "Satish", "गणेश": "Ganesh",
    "कृष्ण": "Krishna", "राम": "Ram", "शिव": "Shiv", "हनुमान": "Hanuman", "अर्जुन": "Arjun",
    "भरत": "Bharat", "यश": "Yash", "ऋषि": "Rishi", "ऋषभ": "Rishabh", "ऋतिक": "Ritik",
    "नरेंद्र": "Narendra", "देवेंद्र": "Devendra", "राजेंद्र": "Rajendra", "सुरेंद्र": "Surendra",
    "धर्मेंद्र": "Dharmendra", "रवींद्र": "Ravindra", "राजकुमार": "Rajkumar", "कमलेश": "Kamlesh",
    "जगदीश": "Jagdish", "सलमान": "Salman", "शंकर": "Shankar", "हंसराज": "Hansraj",
    "क्षितिज": "Kshitij", "ज्ञानेंद्र": "Gyanendra", "मनमोहन": "Manmohan",
    # first names, female
    "प्रिया": "Priya", "सुनीता": "Sunita", "अनीता": "Anita", "कविता": "Kavita", "सरिता": "Sarita",
    "शालिनी": "Shalini", "नेहा": "Neha", "राधा": "Radha", "लक्ष्मी": "Lakshmi", "दुर्गा": "Durga",
    "पार्वती": "Parvati", "सावित्री": "Savitri", "प्रियंका": "Priyanka", "ऐश्वर्या": "Aishwarya",
    "ऋचा": "Richa", "श्रेया": "Shreya", "ज्योति": "Jyoti", "रेखा": "Rekha", "छाया": "Chhaya",
    "अंजलि": "Anjali", "अंजना": "Anjana", "संजना": "Sanjana", "कमला": "Kamala", "ममता": "Mamata",
    "अनुपमा": "Anupama", "शकुंतला": "Shakuntala", "वंदना": "Vandana", "मंजुला": "Manjula",
    "राजकुमारी": "Rajkumari", "श्वेता": "Shweta", "स्वाति": "Swati", "आँचल": "Anchal",
    # surnames
    "शर्मा": "Sharma", "वर्मा": "Varma", "गुप्ता": "Gupta", "मिश्रा": "Mishra", "पांडे": "Pande",
    "त्रिपाठी": "Tripathi", "यादव": "Yadav", "चौहान": "Chauhan", "खन्ना": "Khanna",
    "मल्होत्रा": "Malhotra", "भारद्वाज": "Bhardwaj", "जोशी": "Joshi", "देशमुख": "Deshmukh",
    "पाटिल": "Patil", "ठाकुर": "Thakur", "तेंदुलकर": "Tendulkar", "कुलकर्णी": "Kulkarni",
    "चौधरी": "Chaudhari", "द्विवेदी": "Dwivedi", "विश्वनाथ": "Vishwanath", "थापा": "Thapa",
    # Punjabi / Sikh names
    "सिंह": "Singh", "सिंहल": "Singhal", "कौर": "Kaur", "गिल": "Gil", "हरप्रीत": "Harpreet",
    "गुरप्रीत": "Gurpreet", "जसप्रीत": "Jaspreet", "संदीप": "Sandeep", "प्रदीप": "Pradeep",
    "सुखदीप": "Sukhdeep", "नवजीत": "Navjeet", "अमरजीत": "Amarjeet", "रणवीर": "Ranveer",
    "महावीर": "Mahaveer", "धालीवाल": "Dhaliwal", "अग्रवाल": "Agrawal", "तिवारी": "Tiwari",
    "गायकवाड़": "Gayakwad", "द्रविड़": "Dravid",
    # Urdu-origin names, with nukta letters
    "मोहम्मद": "Mohammad", "अहमद": "Ahmad", "अली": "Ali", "हुसैन": "Husain", "हसन": "Hasan",
    "इमरान": "Imran", "आमिर": "Amir", "रहमान": "Rahman", "सलीम": "Salim", "करीम": "Karim",
    "नूर": "Nur", "अजूद्दीन": "Ajuddin", "ख़ान": "Khan", "शाहरुख़": "Shahrukh", "फ़ातिमा": "Fatima",
    "ज़ैनब": "Zainab", "क़ुरैशी": "Quraishi", "ग़ालिब": "Ghalib", "अख़्तर": "Akhtar",
    "इरफ़ान": "Irfan", "रज़ा": "Raza", "ज़ाकिर": "Zakir",
    # names written in Devanagari from other languages
    "जॉन": "Jon", "ऑस्कर": "Oskar", "डॉक्टर": "Doktar",
}


@pytest.mark.parametrize(("devanagari", "latin"), COMMON_NAMES.items())
def test_common_names(devanagari, latin):
    assert devanagari_to_latin(devanagari) == latin


def test_example_from_the_requirement():
    assert devanagari_to_latin("राहुल शर्मा") == "Rahul Sharma"


@pytest.mark.parametrize(
    ("devanagari", "latin"),
    [
        ("मोहम्मद अजूद्दीन", "Mohammad Ajuddin"),
        ("हरप्रीत सिंह", "Harpreet Singh"),
        ("राहुल द्रविड़", "Rahul Dravid"),
        ("सचिन रमेश तेंदुलकर", "Sachin Ramesh Tendulkar"),
        ("प्रिया  पटेल", "Priya Patel"),  # extra space is tidied
    ],
)
def test_full_names(devanagari, latin):
    assert devanagari_to_latin(devanagari) == latin


def test_a_trailing_vowel_is_kept_where_the_word_ends_in_a_joined_cluster():
    assert devanagari_to_latin("सत्य") == "Satya"
    assert devanagari_to_latin("धर्म") == "Dharma"


def test_silent_a_is_not_dropped_before_the_last_syllable_or_a_doubled_cluster():
    assert devanagari_to_latin("समझ") == "Samajh"
    assert devanagari_to_latin("मोहम्मद") == "Mohammad"


def test_latin_text_is_left_alone_and_mixed_text_is_converted_in_place():
    assert devanagari_to_latin("Rahul Sharma") == "Rahul Sharma"
    assert devanagari_to_latin("Rahul शर्मा") == "Rahul Sharma"
    assert devanagari_to_latin("Dr. राहुल") == "Dr. Rahul"


def test_zero_width_joiners_and_dandas_do_not_break_the_name():
    assert devanagari_to_latin("क्‍ष") == devanagari_to_latin("क्ष")
    assert devanagari_to_latin("राम।") == "Ram."


def test_devanagari_digits_become_ascii_digits():
    assert devanagari_to_latin("राहुल १२३") == "Rahul 123"


def test_output_is_plain_ascii_for_every_devanagari_character():
    for code in range(0x0900, 0x0980):
        for text in (chr(code), "क" + chr(code), chr(code) + "क", "क" + chr(code) + "क"):
            assert to_latin_name(text).name.isascii() or to_latin_name(text).original is None


def test_random_devanagari_never_raises_and_always_gives_ascii():
    rng = random.Random(2026)
    characters = [chr(code) for code in range(0x0900, 0x0980)] + ["‌", "‍"]
    for _ in range(3000):
        text = " ".join(
            "".join(rng.choice(characters) for _ in range(rng.randint(1, 8)))
            for _ in range(rng.randint(1, 3))
        )
        assert devanagari_to_latin(text).isascii()
        assert to_latin_name(text).name is not None


# ------------------------------------------------------------------ to_latin_name --

def test_devanagari_name_is_stored_in_latin_with_the_original_kept():
    assert to_latin_name("राहुल शर्मा") == LatinName("Rahul Sharma", "राहुल शर्मा")


def test_the_original_is_kept_exactly_as_received_apart_from_outer_spaces():
    assert to_latin_name("  मोहम्मद अजूद्दीन ") == LatinName("Mohammad Ajuddin", "मोहम्मद अजूद्दीन")


@pytest.mark.parametrize("value", ["Rahul Sharma", "participant_001", "Not provided", "", None])
def test_names_without_devanagari_are_unchanged_and_have_no_original(value):
    assert to_latin_name(value) == LatinName(value, None)


def test_a_name_that_cannot_be_converted_is_kept_as_received(monkeypatch):
    def broken(*_args, **_kwargs):
        raise RuntimeError("library failure")

    monkeypatch.setattr("app.domain.names.transliterate", broken)
    assert to_latin_name("राहुल शर्मा") == LatinName("राहुल शर्मा", None)


@pytest.mark.parametrize("value", ["्", "‍", "ः", "।"])
def test_a_name_with_nothing_to_spell_is_not_turned_into_an_empty_name(value):
    result = to_latin_name(value)
    assert result.name  # never empty
