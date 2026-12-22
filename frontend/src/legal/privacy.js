const en = {
  title: "Privacy policy",
  intro: [
    "BookBazz is a website for buying, selling and trading secondhand books. It is run by Nitush, who is responsible for the information described here. This page says what we keep about you, why, and what you can do about it.",
  ],
  sections: [
    {
      title: "In short",
      list: [
        "No ads and no tracking, and we don't sell your information.",
        "Other readers never see your email.",
        "You can download everything or delete your account at any time.",
      ],
    },
    {
      title: "What we keep and why",
      list: [
        [
          "Your account",
          "email, name, gender, site language, when you joined, and when you accepted these texts. The email is for logging in and for messages about your account. The gender is only for correct Hebrew grammar. Your password is stored in a form that nobody can read, not even us.",
        ],
        [
          "Your books",
          "what you write about them, prices, photos, your wishlist, and the books you marked as sold or bought. We remove the location and camera details from photos.",
        ],
        ["Pickup cities", "the names of the cities you chose and where they are on the map. Never your address."],
        ["Chats and trades", "the messages and photos you send, and the steps of each trade."],
        ["Safety", "who you blocked, the reports you send, and a copy of what was reported."],
        [
          "Technical information",
          "your internet (IP) address, to stop password guessing and abuse. It also appears in the short-term records of our hosting company.",
        ],
      ],
    },
    {
      title: "Do you have to give it?",
      text: [
        "No law requires you to give us any of this. You can't open an account without an email, a name, a gender and a password. Everything else is your choice, but some parts of the site won't work without it: you can't sell a book without describing it, for example.",
      ],
    },
    {
      title: "Who can see it",
      list: [
        [
          "Anyone, even without an account",
          "your books for sale: what you wrote about them, their photos, the price and your pickup cities. They don't see who is selling.",
        ],
        [
          "Every reader with an account",
          "also your name and gender, when you joined, your wishlist, and which books are yours.",
        ],
        ["Only you", "your email, the books you sold and bought, their final prices and your stats."],
        [
          "The two people in a chat",
          "its messages. Chats are not end-to-end encrypted, so we are technically able to open them. We only do that to handle a report, to fix a fault, or when the law requires it.",
        ],
      ],
    },
    {
      title: "Companies that help us run the site",
      text: [
        "They get only what their job needs. Some of them are outside Israel, in the European Union and the United States.",
      ],
      list: [
        ["Render", "runs the site, in Frankfurt, Germany."],
        ["Neon", "keeps the database, in Frankfurt, Germany."],
        ["Cloudinary", "keeps and shows the photos."],
        ["Brevo", "sends our emails, so it gets your email address."],
        ["OpenRouter", "passes requests to the AI behind Bazz and “Read the cover”. See the next section."],
        [
          "Google Books and Open Library",
          "find a book by its barcode or title. We don't tell them who is asking. When you choose a cover for your wishlist, the pictures load straight from Open Library and the Internet Archive, so they can see your IP address, like any site you visit.",
        ],
        ["OpenStreetMap", "finds the cities you search for. We don't tell it who is asking."],
        ["Sentry", "tells us when something on the site breaks. These reports carry no personal information."],
      ],
    },
    {
      title: "Bazz and AI",
      text: [
        "When you use Bazz, we send the AI what you write or choose and the last few messages of your chat with Bazz. When you ask for suggestions, we also send the titles and authors on your wishlist and of books you bought, and your genres. For answers in Hebrew we add whether to write to you as a man or a woman.",
        "“Read the cover” sends the AI the photo you choose, made smaller and without the location and camera details.",
        "We never send your name, email, cities or your chats with other readers. Don't write personal details to Bazz.",
        "The request goes through OpenRouter to a company that runs the AI model. We ask OpenRouter to use only companies that don't collect it to train AI. They may still keep it for a limited time, to prevent abuse.",
        "If you don't want this, don't write to Bazz, choose “Random books”, which doesn't use AI, and type the book's details yourself.",
      ],
    },
    {
      title: "How long we keep it",
      text: [
        "For as long as you have an account. When you delete it, your books, photos, wishlist, cities and the messages you wrote are erased. These stay:",
      ],
      list: [
        "The other person's own messages in your chats, next to “Deleted user”.",
        "Reports and the copy of what was reported, which can include your name, for as long as we need them to keep the site safe.",
        "Backup copies, until newer ones replace them.",
      ],
    },
    {
      title: "What we save in your browser",
      text: [
        "Two things: what keeps you logged in, and the language you chose. Nothing is for ads or for following you, so there is no cookie notice to accept.",
      ],
    },
    {
      title: "Your rights",
      text: [
        "You can see your information, correct it, download it and delete it. Most of this is in [account settings](/account). For anything else, or if you can't log in, [contact us](/contact). You can also complain to the Privacy Protection Authority in Israel.",
      ],
    },
    {
      title: "Security",
      text: [
        "The connection to the site is encrypted, logins are limited, and only people who run the site can open its management pages. No site can promise that nothing will ever go wrong. If your information is exposed in a way that could harm you, we will tell you.",
      ],
    },
    {
      title: "Age and changes",
      text: [
        "BookBazz is for people aged 18 and over. If we change something important on this page, we'll ask you to accept the new version when you visit.",
      ],
    },
  ],
};

const he = {
  title: "מדיניות פרטיות",
  intro: [
    "BookBazz הוא אתר לקנייה, למכירה ולהחלפה של ספרים יד שנייה. את האתר מפעיל Nitush, האחראי למידע שמתואר כאן. בעמוד הזה כתוב מה אנחנו שומרים עליכם, למה, ומה אפשר לעשות בקשר לזה.",
  ],
  sections: [
    {
      title: "בקצרה",
      list: [
        "אין פרסומות ואין מעקב, ואנחנו לא מוכרים את המידע שלכם.",
        "משתמשים אחרים אף פעם לא רואים את האימייל שלכם.",
        "אפשר להוריד את כל המידע או למחוק את החשבון בכל רגע.",
      ],
    },
    {
      title: "מה אנחנו שומרים ולמה",
      list: [
        [
          "החשבון",
          "אימייל, שם, מגדר, שפת האתר, מועד ההצטרפות והמועד שבו אישרתם את המסמכים האלה. האימייל משמש לכניסה ולהודעות על החשבון. המגדר משמש רק לניסוח נכון בעברית. הסיסמה נשמרת בצורה שאף אחד לא יכול לקרוא, גם לא אנחנו.",
        ],
        [
          "הספרים",
          "מה שכתבתם עליהם, מחירים, תמונות, רשימת המשאלות והספרים שסימנתם שנמכרו או נקנו. אנחנו מסירים מהתמונות את פרטי המיקום והמצלמה.",
        ],
        ["ערי איסוף", "שמות הערים שבחרתם ומיקומן על המפה. אף פעם לא הכתובת שלכם."],
        ["צ׳אטים והחלפות", "ההודעות והתמונות ששלחתם, והשלבים של כל החלפה."],
        ["בטיחות", "את מי חסמתם, הדיווחים ששלחתם ועותק של מה שדווח."],
        [
          "מידע טכני",
          "כתובת האינטרנט (IP) שלכם, כדי למנוע ניחוש סיסמאות ושימוש לרעה. היא מופיעה גם ברישומים לטווח קצר של חברת האחסון.",
        ],
      ],
    },
    {
      title: "האם חייבים למסור את המידע?",
      text: [
        "שום חוק לא מחייב אתכם למסור לנו את המידע. אי אפשר לפתוח חשבון בלי אימייל, שם, מגדר וסיסמה. כל השאר לבחירתכם, אבל חלק מהאתר לא יעבוד בלעדיו: למשל, אי אפשר למכור ספר בלי לתאר אותו.",
      ],
    },
    {
      title: "מי רואה את המידע",
      list: [
        ["כל אחד, גם בלי חשבון", "הספרים שלכם למכירה: מה שכתבתם עליהם, התמונות, המחיר וערי האיסוף. לא רואים מי מוכר."],
        ["כל מי שיש לו חשבון", "גם השם והמגדר שלכם, מועד ההצטרפות, רשימת המשאלות ואילו ספרים שלכם."],
        ["רק אתם", "האימייל, הספרים שמכרתם וקניתם, המחירים הסופיים והסטטיסטיקה שלכם."],
        [
          "שני המשתתפים בצ׳אט",
          "ההודעות שבו. הצ׳אטים אינם מוצפנים מקצה לקצה, ולכן מבחינה טכנית אנחנו יכולים לפתוח אותם. אנחנו עושים את זה רק כדי לטפל בדיווח, לתקן תקלה או כשהחוק מחייב.",
        ],
      ],
    },
    {
      title: "חברות שעוזרות לנו להפעיל את האתר",
      text: ["הן מקבלות רק את מה שנחוץ לתפקיד שלהן. חלקן מחוץ לישראל, באיחוד האירופי ובארצות הברית."],
      list: [
        ["Render", "מפעילה את האתר, בפרנקפורט שבגרמניה."],
        ["Neon", "שומרת את מסד הנתונים, בפרנקפורט שבגרמניה."],
        ["Cloudinary", "שומרת ומציגה את התמונות."],
        ["Brevo", "שולחת את האימיילים שלנו, ולכן מקבלת את כתובת האימייל שלכם."],
        ["OpenRouter", "מעבירה בקשות לבינה המלאכותית של באז ושל „קריאת הכריכה”. פרטים בסעיף הבא."],
        [
          "Google Books ו־Open Library",
          "מוצאות ספר לפי ברקוד או שם. אנחנו לא אומרים להן מי מחפש. כשבוחרים כריכה לרשימת המשאלות, התמונות נטענות ישירות מ־Open Library ומ־Internet Archive, ולכן הם רואים את כתובת ה־IP שלכם, כמו כל אתר שאתם מבקרים בו.",
        ],
        ["OpenStreetMap", "מוצא את הערים שאתם מחפשים. אנחנו לא אומרים לו מי מחפש."],
        ["Sentry", "מודיעה לנו כשמשהו באתר מתקלקל. אין בדיווחים האלה מידע אישי."],
      ],
    },
    {
      title: "באז ובינה מלאכותית",
      text: [
        "כשמשתמשים בבאז, אנחנו שולחים לבינה המלאכותית את מה שכתבתם או בחרתם ואת ההודעות האחרונות בצ׳אט שלכם עם באז. כשמבקשים המלצות, נשלחים גם השמות והסופרים של הספרים ברשימת המשאלות ושל ספרים שקניתם, והז׳אנרים שלכם. לתשובות בעברית אנחנו מוסיפים אם לפנות אליכם בלשון זכר או נקבה.",
        "„קריאת הכריכה” שולחת לבינה המלאכותית את התמונה שבחרתם, מוקטנת ובלי פרטי המיקום והמצלמה.",
        "אנחנו אף פעם לא שולחים את השם, האימייל, הערים או הצ׳אטים שלכם עם משתמשים אחרים. אל תכתבו לבאז פרטים אישיים.",
        "הבקשה עוברת דרך OpenRouter לחברה שמפעילה את מודל הבינה המלאכותית. אנחנו מבקשים מ־OpenRouter להשתמש רק בחברות שלא אוספות את המידע לאימון בינה מלאכותית. ייתכן שהן ישמרו אותו לזמן מוגבל, כדי למנוע שימוש לרעה.",
        "אם זה לא מתאים לכם, אפשר לא לכתוב לבאז, לבחור ב„ספרים אקראיים”, שלא משתמש בבינה מלאכותית, ולהקליד את פרטי הספר בעצמכם.",
      ],
    },
    {
      title: "כמה זמן אנחנו שומרים",
      text: [
        "כל עוד יש לכם חשבון. כשמוחקים אותו, הספרים, התמונות, רשימת המשאלות, הערים וההודעות שכתבתם נמחקים. אלה נשארים:",
      ],
      list: [
        "ההודעות שכתב הצד השני בצ׳אטים שלכם, ליד הכיתוב „משתמש שנמחק”.",
        "דיווחים ועותק של מה שדווח, שיכול לכלול את השם שלכם, כל עוד הם נחוצים לשמירה על בטיחות האתר.",
        "עותקי גיבוי, עד שחדשים מחליפים אותם.",
      ],
    },
    {
      title: "מה אנחנו שומרים בדפדפן",
      text: [
        "שני דברים: מה שמשאיר אתכם מחוברים, והשפה שבחרתם. שום דבר לא נועד לפרסומות או למעקב, ולכן אין הודעת עוגיות שצריך לאשר.",
      ],
    },
    {
      title: "הזכויות שלכם",
      text: [
        "אפשר לראות את המידע שלכם, לתקן אותו, להוריד אותו ולמחוק אותו. רוב הדברים נמצאים ב[הגדרות החשבון](/account). לכל דבר אחר, או אם אי אפשר להתחבר, [צרו קשר](/contact). אפשר גם להתלונן ברשות להגנת הפרטיות.",
      ],
    },
    {
      title: "אבטחה",
      text: [
        "החיבור לאתר מוצפן, מספר ניסיונות הכניסה מוגבל, ורק מי שמפעיל את האתר יכול לפתוח את עמודי הניהול. אף אתר לא יכול להבטיח ששום דבר לא ישתבש. אם המידע שלכם ייחשף באופן שעלול לפגוע בכם, נודיע לכם.",
      ],
    },
    {
      title: "גיל ושינויים",
      text: ["BookBazz מיועד לבני 18 ומעלה. אם נשנה משהו חשוב בעמוד הזה, נבקש מכם לאשר את הגרסה החדשה בביקור הבא."],
    },
  ],
};

export default { en, he };
