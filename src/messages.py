DAY_NAMES = {"tomorrow": {"en": "tomorrow", "hi": "कल"}, "day_after": {"en": "the day after tomorrow", "hi": "परसों"}}

# Nobody says "fourteen dash sixteen" on the phone
TIMES = {
    "09-11": {"en": "9 AM to 11 AM", "hi": "सुबह 9 से 11 बजे"},
    "11-13": {"en": "11 AM to 1 PM", "hi": "दिन में 11 से 1 बजे"},
    "14-16": {"en": "2 PM to 4 PM", "hi": "दोपहर 2 से 4 बजे"},
    "16-18": {"en": "4 PM to 6 PM", "hi": "शाम 4 से 6 बजे"},
}
ANY_TIME = {"en": "in any 2 hour slot from 9 AM to 6 PM", "hi": "सुबह 9 से शाम 6 के बीच किसी भी समय"}
OR = {"en": " or ", "hi": " या "}

MESSAGES = {
    "greet": {"en": "Hello {name}, this is the repair service. For English, press 1.", "hi": "हिंदी के लिए 2 दबाएँ।"},
    "menu": {
        "en": "We are calling about tomorrow's visit for your {appliance}. To confirm your visit, press 1. To cancel your visit, press 2. To reschedule your visit, press 3.",
        "hi": "नमस्ते, यह कॉल आपके {appliance} की कल की विज़िट के बारे में है। विज़िट कन्फर्म करने के लिए 1 दबाएँ। विज़िट रद्द करने के लिए 2 दबाएँ। विज़िट का समय बदलने के लिए 3 दबाएँ।",
    },
    "wrong_key": {"en": "Sorry, that is not a valid choice.", "hi": "माफ़ कीजिए, यह विकल्प सही नहीं है।"},
    "cancelled": {"en": "Your visit is cancelled. Thank you for telling us.", "hi": "आपकी विज़िट रद्द कर दी गई है। बताने के लिए धन्यवाद।"},
    "ask_reason": {
        "en": "Sure, I can cancel it. If you are comfortable sharing, may I know the reason?",
        "hi": "ज़रूर, मैं इसे रद्द कर सकती हूँ। अगर आप बताना चाहें, तो क्या मैं कारण जान सकती हूँ?",
    },
    "suggest_reschedule": {
        "en": "I understand. We can also come {slots}. Would one of these work for you? If not, just say cancel.",
        "hi": "मैं समझती हूँ। हम {slots} आ सकते हैं। क्या इनमें से कोई समय ठीक रहेगा? नहीं तो बस रद्द कह दीजिए।",
    },
    "price_concern": {
        "en": "I understand, the price matters. I will forward this to a team member who can go through it with you.",
        "hi": "मैं समझती हूँ, कीमत ज़रूरी है। मैं यह हमारी टीम को भेज रही हूँ, वे आपसे इस पर बात करेंगे।",
    },
    "confirm_ask": {
        "en": "Thank you, you are booked for tomorrow, {slot}. Please tell me the appliance problem, a landmark near your home and your preferred time slot.",
        "hi": "धन्यवाद, आपका समय कल {slot} है। कृपया खराबी, घर के पास का लैंडमार्क और पसंदीदा समय बताइए।",
    },
    "reschedule_ask": {
        "en": "Sure, let us change it. Please tell me the appliance problem, a landmark and a new time. We can come {slots}.",
        "hi": "ज़रूर, समय बदलते हैं। कृपया खराबी, लैंडमार्क और नया समय बताइए। हम {slots} आ सकते हैं।",
    },
    "released": {"en": "No problem, I have released that slot.", "hi": "कोई बात नहीं, मैंने वह समय छोड़ दिया है।"},
    "slot_full": {"en": "Sorry, {day}, {slot}, is already full.", "hi": "माफ़ कीजिए, {day} {slot} का समय भर चुका है।"},
    "offer": {"en": "We can come {slots}. Which one suits you?", "hi": "हम {slots} आ सकते हैं। कौन सा समय ठीक रहेगा?"},
    "slot_set": {"en": "Your time is confirmed for {day}, {slot}.", "hi": "आपका समय {day} {slot} कन्फर्म हो गया है।"},
    "which_day": {"en": "Is that for tomorrow or the day after tomorrow?", "hi": "यह समय कल के लिए है या परसों के लिए?"},
    "missing_appliance_problem": {"en": "What is the problem with the appliance?", "hi": "मशीन में क्या खराबी है?"},
    "missing_landmark": {"en": "Please tell me a landmark near your home.", "hi": "घर के पास का कोई लैंडमार्क बताइए।"},
    "done": {"en": "All set. The technician will come {day}, {slot}.", "hi": "हो गया। टेक्नीशियन {day} {slot} आएगा।"},
    "urgent": {
        "en": "Please stay away from the appliance. If it is safe, switch it off and unplug it. A team member will call you urgently.",
        "hi": "कृपया मशीन से दूर रहें। सुरक्षित हो तो उसे बंद करके प्लग निकाल दें। हमारी टीम तुरंत आपको कॉल करेगी।",
    },
    "stop_calls": {"en": "Understood, we will not call you again. Goodbye.", "hi": "ठीक है, हम आपको दोबारा कॉल नहीं करेंगे। नमस्ते।"},
    "dont_know": {"en": "I do not have that answer, so a team member will get back to you.", "hi": "मेरे पास इसका जवाब नहीं है, हमारी टीम आपसे संपर्क करेगी।"},
    "offer_visit": {
        "en": "A repair slot has opened tomorrow, {slot}, for your {appliance}. To accept, press 1. To decline, press 2.",
        "hi": "नमस्ते, आपके {appliance} की रिपेयर के लिए कल {slot} का समय खाली हुआ है। यह समय लेने के लिए 1 दबाएँ। मना करने के लिए 2 दबाएँ।",
    },
    "declined": {"en": "No problem, thank you for telling us.", "hi": "कोई बात नहीं, बताने के लिए धन्यवाद।"},
    "human": {"en": "I will pass this to a team member who will help you.", "hi": "मैं यह हमारी टीम को भेज रही हूँ, वे आपकी मदद करेंगे।"},
}


def text(key, lang, **values):
    if "slot" in values:
        values["slot"] = TIMES[values["slot"]][lang]
    return MESSAGES[key][lang].format(**values)
