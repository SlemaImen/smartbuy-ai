"""Centralized translations for SmartBuy AI UI."""

LANGUAGES = {
    "Francais": "fr",
    "English": "en",
    "العربية": "ar",
    "Deutsch": "de",
}

T = {
    # ── Dashboard ───────────────────────────────────────────────────────
    "app_subtitle": {
        "fr": "Shop smarter. Choose better.",
        "en": "Shop smarter. Choose better.",
        "ar": "تسوق بذكاء. اختر الأفضل.",
        "de": "Klüger einkaufen. Besser wählen.",
    },
    "app_desc": {
        "fr": "Assistant d'achat intelligent — compare les offres, explique ses recommandations et vous laisse décider.",
        "en": "Smart shopping assistant — compares offers, explains recommendations and lets you decide.",
        "ar": "مساعد تسوق ذكي — يقارن العروض، يشرح التوصيات ويتركك تقرر.",
        "de": "Intelligenter Einkaufsassistent — vergleicht Angebote, erklärt Empfehlungen und lässt Sie entscheiden.",
    },
    "assistant_ai": {
        "fr": "Assistant AI",
        "en": "AI Assistant",
        "ar": "المساعد الذكي",
        "de": "KI-Assistent",
    },
    "assistant_desc": {
        "fr": "Décrivez votre besoin en langage naturel. L'assistant analyse, recherche et recommande.",
        "en": "Describe your need in natural language. The assistant analyzes, searches and recommends.",
        "ar": "صف احتياجك بلغة طبيعية. المساعد يحلل ويبحث ويوصي.",
        "de": "Beschreiben Sie Ihren Bedarf in natürlicher Sprache. Der Assistent analysiert, sucht und empfiehlt.",
    },
    "comparison": {
        "fr": "Comparaison",
        "en": "Comparison",
        "ar": "المقارنة",
        "de": "Vergleich",
    },
    "comparison_desc": {
        "fr": "Comparez les produits côte à côte : prix total, scores, caractéristiques.",
        "en": "Compare products side by side: total price, scores, features.",
        "ar": "قارن المنتجات جنباً إلى جنب: السعر الإجمالي، النتائج، المواصفات.",
        "de": "Produkte nebeneinander vergleichen: Gesamtpreis, Bewertungen, Eigenschaften.",
    },
    "preferences": {
        "fr": "Préférences",
        "en": "Preferences",
        "ar": "التفضيلات",
        "de": "Einstellungen",
    },
    "preferences_desc": {
        "fr": "Pays de livraison, importance des critères et mémoire.",
        "en": "Delivery country, criteria weights and memory.",
        "ar": "بلد التوصيل، أوزان المعايير والذاكرة.",
        "de": "Lieferland, Kriteriengewichtung und Gedächtnis.",
    },
    "recent_searches": {
        "fr": "Recherches récentes",
        "en": "Recent searches",
        "ar": "عمليات البحث الأخيرة",
        "de": "Letzte Suchen",
    },
    "no_search_yet": {
        "fr": "Aucune recherche récente. Ouvrez **Assistant AI** dans le menu latéral pour commencer.",
        "en": "No recent search. Open **AI Assistant** in the sidebar to start.",
        "ar": "لا توجد عمليات بحث حديثة. افتح **المساعد الذكي** من القائمة الجانبية للبدء.",
        "de": "Keine aktuelle Suche. Öffnen Sie **KI-Assistent** in der Seitenleiste, um zu beginnen.",
    },
    "results": {
        "fr": "résultats",
        "en": "results",
        "ar": "نتائج",
        "de": "Ergebnisse",
    },
    "eligible": {
        "fr": "éligibles",
        "en": "eligible",
        "ar": "مؤهل",
        "de": "berechtigt",
    },
    "review": {
        "fr": "Revoir",
        "en": "Review",
        "ar": "مراجعة",
        "de": "Ansehen",
    },
    "how_it_works": {
        "fr": "Comment fonctionne SmartBuy AI ?",
        "en": "How does SmartBuy AI work?",
        "ar": "كيف يعمل SmartBuy AI؟",
        "de": "Wie funktioniert SmartBuy AI?",
    },
    "country": {
        "fr": "Pays",
        "en": "Country",
        "ar": "البلد",
        "de": "Land",
    },
    "currency": {
        "fr": "Devise",
        "en": "Currency",
        "ar": "العملة",
        "de": "Währung",
    },
    "language": {
        "fr": "Langue",
        "en": "Language",
        "ar": "اللغة",
        "de": "Sprache",
    },

    # ── How it works table ──────────────────────────────────────────────
    "step_describe": {
        "fr": "Décrivez le produit recherché",
        "en": "Describe the product you need",
        "ar": "صف المنتج الذي تبحث عنه",
        "de": "Beschreiben Sie das gewünschte Produkt",
    },
    "step_confirm": {
        "fr": "Validez budget et contraintes",
        "en": "Confirm budget and constraints",
        "ar": "أكد الميزانية والقيود",
        "de": "Budget und Einschränkungen bestätigen",
    },
    "step_search": {
        "fr": "Lancez la comparaison",
        "en": "Launch the comparison",
        "ar": "ابدأ المقارنة",
        "de": "Vergleich starten",
    },
    "step_compare": {
        "fr": "Consultez les résultats",
        "en": "View the results",
        "ar": "اطلع على النتائج",
        "de": "Ergebnisse ansehen",
    },
    "step_decide": {
        "fr": "Comparez les finalistes",
        "en": "Compare the finalists",
        "ar": "قارن المرشحين النهائيين",
        "de": "Finalisten vergleichen",
    },
    "step_buy": {
        "fr": "Ouvrez le site du vendeur",
        "en": "Open the seller's website",
        "ar": "افتح موقع البائع",
        "de": "Website des Verkäufers öffnen",
    },
    "step_r_describe": {
        "fr": "Analyse la demande",
        "en": "Analyzes the request",
        "ar": "يحلل الطلب",
        "de": "Analysiert die Anfrage",
    },
    "step_r_confirm": {
        "fr": "Critères structurés et modifiables",
        "en": "Structured and editable criteria",
        "ar": "معايير منظمة وقابلة للتعديل",
        "de": "Strukturierte und bearbeitbare Kriterien",
    },
    "step_r_search": {
        "fr": "Interroge les sources",
        "en": "Queries the sources",
        "ar": "يستعلم المصادر",
        "de": "Fragt die Quellen ab",
    },
    "step_r_compare": {
        "fr": "Filtre, classe et explique",
        "en": "Filters, ranks and explains",
        "ar": "يصفي ويرتب ويشرح",
        "de": "Filtert, sortiert und erklärt",
    },
    "step_r_decide": {
        "fr": "Compromis et alternatives",
        "en": "Trade-offs and alternatives",
        "ar": "التنازلات والبدائل",
        "de": "Kompromisse und Alternativen",
    },
    "step_r_buy": {
        "fr": "Redirection — aucun achat automatique",
        "en": "Redirect — no automatic purchase",
        "ar": "إعادة توجيه — بدون شراء تلقائي",
        "de": "Weiterleitung — kein automatischer Kauf",
    },

    # ── Assistant page ──────────────────────────────────────────────────
    "assistant_title": {
        "fr": "Assistant AI Shopping",
        "en": "AI Shopping Assistant",
        "ar": "مساعد التسوق الذكي",
        "de": "KI-Einkaufsassistent",
    },
    "assistant_subtitle": {
        "fr": "Décrivez votre besoin — confirmez — lancez la recherche — comparez — décidez.",
        "en": "Describe your need — confirm — search — compare — decide.",
        "ar": "صف احتياجك — أكّد — ابحث — قارن — قرر.",
        "de": "Bedarf beschreiben — bestätigen — suchen — vergleichen — entscheiden.",
    },
    "search_placeholder": {
        "fr": "Ex : Je cherche un ordinateur portable neuf pour programmer, 16 Go de RAM, SSD 512 Go, budget max 1000 euros.",
        "en": "E.g.: I'm looking for a new laptop for programming, 16 GB RAM, 512 GB SSD, max budget 1000 EUR.",
        "ar": "مثال: أبحث عن حاسوب محمول جديد للبرمجة، 16 جيجا رام، SSD 512 جيجا، ميزانية قصوى 1000 يورو.",
        "de": "Z.B.: Ich suche einen neuen Laptop zum Programmieren, 16 GB RAM, 512 GB SSD, max. 1000 EUR.",
    },
    "btn_search": {
        "fr": "Analyser et rechercher",
        "en": "Analyze and search",
        "ar": "تحليل والبحث",
        "de": "Analysieren und suchen",
    },
    "examples": {
        "fr": "Exemples",
        "en": "Examples",
        "ar": "أمثلة",
        "de": "Beispiele",
    },
    "per_page": {
        "fr": "Produits par page",
        "en": "Products per page",
        "ar": "منتجات في الصفحة",
        "de": "Produkte pro Seite",
    },
    "progress_analyze": {
        "fr": "Analyse de votre demande...",
        "en": "Analyzing your request...",
        "ar": "جاري تحليل طلبك...",
        "de": "Analyse Ihrer Anfrage...",
    },
    "progress_search": {
        "fr": "Recherche de produits en ligne...",
        "en": "Searching for products online...",
        "ar": "البحث عن منتجات عبر الإنترنت...",
        "de": "Online nach Produkten suchen...",
    },
    "progress_normalize": {
        "fr": "Normalisation des données...",
        "en": "Normalizing data...",
        "ar": "تطبيع البيانات...",
        "de": "Daten normalisieren...",
    },
    "progress_filter": {
        "fr": "Filtrage par contraintes...",
        "en": "Filtering by constraints...",
        "ar": "التصفية حسب القيود...",
        "de": "Filtern nach Einschränkungen...",
    },
    "progress_goals": {
        "fr": "Évaluation des objectifs...",
        "en": "Evaluating goals...",
        "ar": "تقييم الأهداف...",
        "de": "Ziele bewerten...",
    },
    "progress_scoring": {
        "fr": "Scoring multi-critères...",
        "en": "Multi-criteria scoring...",
        "ar": "التقييم متعدد المعايير...",
        "de": "Multi-Kriterien-Bewertung...",
    },
    "progress_recommend": {
        "fr": "Génération des recommandations...",
        "en": "Generating recommendations...",
        "ar": "إنشاء التوصيات...",
        "de": "Empfehlungen generieren...",
    },
    "found": {
        "fr": "Trouvés",
        "en": "Found",
        "ar": "وُجد",
        "de": "Gefunden",
    },
    "best_score": {
        "fr": "Meilleur score",
        "en": "Best score",
        "ar": "أفضل نتيجة",
        "de": "Beste Bewertung",
    },
    "price_1": {
        "fr": "Prix #1",
        "en": "Price #1",
        "ar": "سعر #1",
        "de": "Preis #1",
    },
    "tab_recommendations": {
        "fr": "Recommandations",
        "en": "Recommendations",
        "ar": "التوصيات",
        "de": "Empfehlungen",
    },
    "tab_table": {
        "fr": "Tableau comparatif",
        "en": "Comparison table",
        "ar": "جدول المقارنة",
        "de": "Vergleichstabelle",
    },
    "tab_charts": {
        "fr": "Analyses",
        "en": "Analytics",
        "ar": "التحليلات",
        "de": "Analysen",
    },
    "tab_rejected": {
        "fr": "Rejetés",
        "en": "Rejected",
        "ar": "المرفوضة",
        "de": "Abgelehnt",
    },
    "seller": {
        "fr": "Vendeur",
        "en": "Seller",
        "ar": "البائع",
        "de": "Verkäufer",
    },
    "score": {
        "fr": "Score",
        "en": "Score",
        "ar": "النتيجة",
        "de": "Bewertung",
    },
    "goals_compliance": {
        "fr": "Objectifs",
        "en": "Goals",
        "ar": "الأهداف",
        "de": "Ziele",
    },
    "budget": {
        "fr": "Budget",
        "en": "Budget",
        "ar": "الميزانية",
        "de": "Budget",
    },
    "ram": {
        "fr": "RAM",
        "en": "RAM",
        "ar": "الذاكرة",
        "de": "RAM",
    },
    "storage": {
        "fr": "Stockage",
        "en": "Storage",
        "ar": "التخزين",
        "de": "Speicher",
    },
    "price": {
        "fr": "Prix",
        "en": "Price",
        "ar": "السعر",
        "de": "Preis",
    },
    "performance": {
        "fr": "Performance",
        "en": "Performance",
        "ar": "الأداء",
        "de": "Leistung",
    },
    "reviews": {
        "fr": "Avis",
        "en": "Reviews",
        "ar": "التقييمات",
        "de": "Bewertungen",
    },
    "battery": {
        "fr": "Batterie",
        "en": "Battery",
        "ar": "البطارية",
        "de": "Akku",
    },
    "warranty": {
        "fr": "Garantie",
        "en": "Warranty",
        "ar": "الضمان",
        "de": "Garantie",
    },
    "total_price": {
        "fr": "Prix total",
        "en": "Total price",
        "ar": "السعر الإجمالي",
        "de": "Gesamtpreis",
    },
    "data_complete": {
        "fr": "Données complètes",
        "en": "Data complete",
        "ar": "بيانات كاملة",
        "de": "Daten vollständig",
    },
    "not_provided": {
        "fr": "non communiqué",
        "en": "not provided",
        "ar": "غير متوفر",
        "de": "nicht angegeben",
    },
    "view_seller": {
        "fr": "Voir chez le vendeur",
        "en": "View at seller",
        "ar": "عرض لدى البائع",
        "de": "Beim Verkäufer ansehen",
    },
    "source": {
        "fr": "Source",
        "en": "Source",
        "ar": "المصدر",
        "de": "Quelle",
    },
    "collected": {
        "fr": "Collecté le",
        "en": "Collected on",
        "ar": "جُمع في",
        "de": "Erfasst am",
    },
    "verify_price": {
        "fr": "Vérifiez le prix final chez le vendeur",
        "en": "Verify the final price at the seller",
        "ar": "تحقق من السعر النهائي لدى البائع",
        "de": "Überprüfen Sie den Endpreis beim Verkäufer",
    },
    "page_of": {
        "fr": "Page {current} / {total} ({start}-{end} sur {items} produits)",
        "en": "Page {current} / {total} ({start}-{end} of {items} products)",
        "ar": "صفحة {current} / {total} ({start}-{end} من {items} منتج)",
        "de": "Seite {current} / {total} ({start}-{end} von {items} Produkten)",
    },
    "first": {
        "fr": "Début",
        "en": "First",
        "ar": "البداية",
        "de": "Anfang",
    },
    "previous": {
        "fr": "Préc.",
        "en": "Prev.",
        "ar": "السابق",
        "de": "Zurück",
    },
    "next": {
        "fr": "Suiv.",
        "en": "Next",
        "ar": "التالي",
        "de": "Weiter",
    },
    "last": {
        "fr": "Fin",
        "en": "Last",
        "ar": "النهاية",
        "de": "Ende",
    },
    "no_eligible": {
        "fr": "Aucun produit éligible. {n} produits rejetés.",
        "en": "No eligible product. {n} products rejected.",
        "ar": "لا يوجد منتج مؤهل. {n} منتجات مرفوضة.",
        "de": "Kein geeignetes Produkt. {n} Produkte abgelehnt.",
    },
    "rejected_products": {
        "fr": "Produits rejetés",
        "en": "Rejected products",
        "ar": "المنتجات المرفوضة",
        "de": "Abgelehnte Produkte",
    },
    "rejected_caption": {
        "fr": "Ne respectent pas vos contraintes obligatoires.",
        "en": "Do not meet your mandatory constraints.",
        "ar": "لا تستوفي القيود الإلزامية.",
        "de": "Erfüllen Ihre Pflichtanforderungen nicht.",
    },
    "all_eligible": {
        "fr": "Aucun produit rejeté — tous les résultats sont éligibles.",
        "en": "No rejected product — all results are eligible.",
        "ar": "لا توجد منتجات مرفوضة — جميع النتائج مؤهلة.",
        "de": "Kein abgelehntes Produkt — alle Ergebnisse sind berechtigt.",
    },
    "multi_criteria_profile": {
        "fr": "Profil multi-critères",
        "en": "Multi-criteria profile",
        "ar": "ملف متعدد المعايير",
        "de": "Multi-Kriterien-Profil",
    },
    "price_vs_score": {
        "fr": "Prix vs Score",
        "en": "Price vs Score",
        "ar": "السعر مقابل النتيجة",
        "de": "Preis vs Bewertung",
    },
    "goals_detail": {
        "fr": "Conformité aux objectifs",
        "en": "Goal compliance",
        "ar": "الامتثال للأهداف",
        "de": "Zielkonformität",
    },
    "brand": {
        "fr": "Marque",
        "en": "Brand",
        "ar": "العلامة التجارية",
        "de": "Marke",
    },
    "product": {
        "fr": "Produit",
        "en": "Product",
        "ar": "المنتج",
        "de": "Produkt",
    },
    "rank": {
        "fr": "Rang",
        "en": "Rank",
        "ar": "الترتيب",
        "de": "Rang",
    },
    "positioning": {
        "fr": "Positionnement",
        "en": "Positioning",
        "ar": "التموضع",
        "de": "Positionierung",
    },

    # ── Comparison page ─────────────────────────────────────────────────
    "comparison_title": {
        "fr": "Comparaison de produits",
        "en": "Product comparison",
        "ar": "مقارنة المنتجات",
        "de": "Produktvergleich",
    },
    "comparison_subtitle": {
        "fr": "Prix total, caractéristiques, scores et compromis",
        "en": "Total price, features, scores and trade-offs",
        "ar": "السعر الإجمالي، المواصفات، النتائج والتنازلات",
        "de": "Gesamtpreis, Eigenschaften, Bewertungen und Kompromisse",
    },
    "select_products": {
        "fr": "Sélectionnez les produits à comparer",
        "en": "Select products to compare",
        "ar": "اختر المنتجات للمقارنة",
        "de": "Produkte zum Vergleichen auswählen",
    },
    "min_2_products": {
        "fr": "Sélectionnez au moins 2 produits.",
        "en": "Select at least 2 products.",
        "ar": "اختر منتجين على الأقل.",
        "de": "Wählen Sie mindestens 2 Produkte.",
    },
    "side_by_side": {
        "fr": "Vue côte à côte",
        "en": "Side by side view",
        "ar": "عرض جنباً إلى جنب",
        "de": "Nebeneinander-Ansicht",
    },
    "best_choice": {
        "fr": "Meilleur choix",
        "en": "Best choice",
        "ar": "أفضل اختيار",
        "de": "Beste Wahl",
    },
    "tradeoffs": {
        "fr": "Compromis",
        "en": "Trade-offs",
        "ar": "التنازلات",
        "de": "Kompromisse",
    },
    "best_price": {
        "fr": "Meilleur prix",
        "en": "Best price",
        "ar": "أفضل سعر",
        "de": "Bester Preis",
    },
    "best_score_label": {
        "fr": "Meilleur score",
        "en": "Best score",
        "ar": "أفضل نتيجة",
        "de": "Beste Bewertung",
    },
    "best_compliance": {
        "fr": "Meilleure conformité",
        "en": "Best compliance",
        "ar": "أفضل امتثال",
        "de": "Beste Konformität",
    },
    "no_purchase": {
        "fr": "SmartBuy AI ne réalise aucun achat. Ouvrez le site du vendeur pour vérifier et acheter.",
        "en": "SmartBuy AI does not make purchases. Open the seller's website to verify and buy.",
        "ar": "SmartBuy AI لا يقوم بأي عملية شراء. افتح موقع البائع للتحقق والشراء.",
        "de": "SmartBuy AI tätigt keine Käufe. Öffnen Sie die Website des Verkäufers, um zu prüfen und zu kaufen.",
    },
    "no_results": {
        "fr": "Aucun résultat à comparer. Lancez une recherche dans **Assistant AI**.",
        "en": "No results to compare. Start a search in **AI Assistant**.",
        "ar": "لا توجد نتائج للمقارنة. ابدأ بحثاً في **المساعد الذكي**.",
        "de": "Keine Ergebnisse zum Vergleichen. Starten Sie eine Suche im **KI-Assistenten**.",
    },
    "view_offer": {
        "fr": "Voir l'offre",
        "en": "View offer",
        "ar": "عرض العرض",
        "de": "Angebot ansehen",
    },

    # ── Preferences page ────────────────────────────────────────────────
    "prefs_title": {
        "fr": "Préférences utilisateur",
        "en": "User preferences",
        "ar": "تفضيلات المستخدم",
        "de": "Benutzereinstellungen",
    },
    "prefs_caption": {
        "fr": "Ces réglages seront utilisés pour toutes vos recherches.",
        "en": "These settings will be used for all your searches.",
        "ar": "سيتم استخدام هذه الإعدادات لجميع عمليات البحث.",
        "de": "Diese Einstellungen gelten für alle Ihre Suchen.",
    },
    "delivery_currency": {
        "fr": "Livraison et devise",
        "en": "Delivery and currency",
        "ar": "التوصيل والعملة",
        "de": "Lieferung und Währung",
    },
    "delivery_country": {
        "fr": "Pays de livraison",
        "en": "Delivery country",
        "ar": "بلد التوصيل",
        "de": "Lieferland",
    },
    "scoring_weights": {
        "fr": "Pondération des critères",
        "en": "Criteria weights",
        "ar": "أوزان المعايير",
        "de": "Kriteriengewichtung",
    },
    "weights_caption": {
        "fr": "Ajustez l'importance relative. Les poids sont normalisés à 100%.",
        "en": "Adjust the relative importance. Weights are normalized to 100%.",
        "ar": "اضبط الأهمية النسبية. يتم تطبيع الأوزان إلى 100%.",
        "de": "Passen Sie die relative Bedeutung an. Gewichte werden auf 100% normalisiert.",
    },
    "scoring_info": {
        "fr": "Le Rule-Based Agent filtre les non-conformes. Le Utility-Based Agent classe les éligibles avec ces poids.",
        "en": "The Rule-Based Agent filters non-compliant products. The Utility-Based Agent ranks eligible ones with these weights.",
        "ar": "يقوم العامل القائم على القواعد بتصفية المنتجات غير المطابقة. يرتب العامل القائم على المنفعة المنتجات المؤهلة بهذه الأوزان.",
        "de": "Der regelbasierte Agent filtert nicht konforme Produkte. Der nutzenbasierte Agent ordnet berechtigte mit diesen Gewichten.",
    },
    "category": {
        "fr": "Catégorie",
        "en": "Category",
        "ar": "الفئة",
        "de": "Kategorie",
    },
    "save": {
        "fr": "Enregistrer",
        "en": "Save",
        "ar": "حفظ",
        "de": "Speichern",
    },
    "reset": {
        "fr": "Réinitialiser",
        "en": "Reset",
        "ar": "إعادة تعيين",
        "de": "Zurücksetzen",
    },
    "saved_ok": {
        "fr": "Préférences enregistrées.",
        "en": "Preferences saved.",
        "ar": "تم حفظ التفضيلات.",
        "de": "Einstellungen gespeichert.",
    },
    "how_scoring": {
        "fr": "Comment le scoring fonctionne",
        "en": "How scoring works",
        "ar": "كيف يعمل التقييم",
        "de": "Wie die Bewertung funktioniert",
    },

    # ── Conversation, cards and memory ──────────────────────────────────
    "chat_welcome": {
        "fr": "Bonjour ! Que souhaitez-vous acheter ? Décrivez votre besoin, je cherche, je compare et je vous conseille.",
        "en": "Hello! What would you like to buy? Describe your need, and I will search, compare and advise you.",
        "ar": "مرحباً! ماذا تود أن تشتري؟ صف احتياجك وسأبحث وأقارن وأنصحك.",
        "de": "Hallo! Was möchten Sie kaufen? Beschreiben Sie Ihren Bedarf, ich suche, vergleiche und berate Sie.",
    },
    "chat_input": {
        "fr": "Écrivez votre message...",
        "en": "Write your message...",
        "ar": "اكتب رسالتك...",
        "de": "Schreiben Sie Ihre Nachricht...",
    },
    "new_chat": {
        "fr": "Nouvelle conversation",
        "en": "New conversation",
        "ar": "محادثة جديدة",
        "de": "Neue Unterhaltung",
    },
    "chat_refusal": {
        "fr": "Je ne peux pas répondre à cette demande. Décrivez-moi un produit que vous cherchez.",
        "en": "I can't help with that request. Tell me about a product you are looking for.",
        "ar": "لا يمكنني الرد على هذا الطلب. صف لي منتجاً تبحث عنه.",
        "de": "Bei dieser Anfrage kann ich nicht helfen. Beschreiben Sie ein gesuchtes Produkt.",
    },
    "chat_partial": {
        "fr": "Voici ce que j'ai trouvé pour le moment.",
        "en": "Here is what I found so far.",
        "ar": "هذا ما وجدته حتى الآن.",
        "de": "Das habe ich bisher gefunden.",
    },
    "chat_details": {
        "fr": "Voici les détails du produit #{rank}.",
        "en": "Here are the details of product #{rank}.",
        "ar": "إليك تفاصيل المنتج #{rank}.",
        "de": "Hier sind die Details zu Produkt #{rank}.",
    },
    "chat_bad_rank": {
        "fr": "Je ne trouve pas ces numéros dans les résultats actuels.",
        "en": "I can't find those numbers in the current results.",
        "ar": "لا أجد هذه الأرقام في النتائج الحالية.",
        "de": "Diese Nummern finde ich nicht in den aktuellen Ergebnissen.",
    },
    "chat_found": {
        "fr": "J'ai gardé {eligible} offres sur {found}. La mieux classée est {name}, à {price} EUR (score {score}/100).",
        "en": "I kept {eligible} of {found} offers. The top one is {name}, at {price} EUR (score {score}/100).",
        "ar": "احتفظت بـ {eligible} من أصل {found} عرضاً. الأفضل هو {name} بسعر {price} EUR (النتيجة {score}/100).",
        "de": "{eligible} von {found} Angeboten passen. Am besten bewertet: {name} für {price} EUR ({score}/100).",
    },
    "chat_cheapest": {
        "fr": "La moins chère est la #{rank}, à {price} EUR.",
        "en": "The cheapest is #{rank}, at {price} EUR.",
        "ar": "الأرخص هو #{rank} بسعر {price} EUR.",
        "de": "Am günstigsten ist #{rank} für {price} EUR.",
    },
    "chat_already_cheapest": {
        "fr": "Le #{rank}, à {price} EUR, est déjà l'offre la moins chère de cette recherche. Pour en voir d'autres, changez un critère.",
        "en": "#{rank}, at {price} EUR, is already the cheapest offer in this search. Change a criterion to see others.",
        "ar": "#{rank} بسعر {price} EUR هو بالفعل أرخص عرض في هذا البحث. غيّر أحد المعايير لرؤية عروض أخرى.",
        "de": "#{rank} für {price} EUR ist bereits das günstigste Angebot dieser Suche. Ändern Sie ein Kriterium für andere Angebote.",
    },
    "chat_relax": {
        "fr": "Essayez un budget plus élevé ou retirez une contrainte.",
        "en": "Try a higher budget or remove a constraint.",
        "ar": "جرّب ميزانية أعلى أو أزل أحد القيود.",
        "de": "Versuchen Sie ein höheres Budget oder weniger Vorgaben.",
    },
    "chat_compare": {
        "fr": "Le #{best} a le meilleur score. Le moins cher est le #{cheapest}, à {price} EUR.",
        "en": "#{best} has the best score. The cheapest is #{cheapest}, at {price} EUR.",
        "ar": "#{best} لديه أفضل نتيجة. الأرخص هو #{cheapest} بسعر {price} EUR.",
        "de": "#{best} hat die beste Bewertung. Am günstigsten ist #{cheapest} für {price} EUR.",
    },
    "ask_budget": {
        "fr": "Quel est votre budget maximum ?",
        "en": "What is your maximum budget?",
        "ar": "ما هي ميزانيتك القصوى؟",
        "de": "Wie hoch ist Ihr maximales Budget?",
    },
    "no_matter": {
        "fr": "Peu importe",
        "en": "No preference",
        "ar": "لا يهم",
        "de": "Egal",
    },
    "sug_cheaper": {
        "fr": "Moins cher",
        "en": "Cheaper",
        "ar": "أرخص",
        "de": "Günstiger",
    },
    "sug_ram": {
        "fr": "Plus de RAM",
        "en": "More RAM",
        "ar": "ذاكرة أكبر",
        "de": "Mehr RAM",
    },
    "sug_reviews": {
        "fr": "Mieux noté",
        "en": "Better rated",
        "ar": "تقييم أفضل",
        "de": "Besser bewertet",
    },
    "sug_compare": {
        "fr": "Compare le 1 et le 2",
        "en": "Compare 1 and 2",
        "ar": "قارن 1 و 2",
        "de": "Vergleiche 1 und 2",
    },
    "step_thinking": {
        "fr": "Réflexion...",
        "en": "Thinking...",
        "ar": "جاري التفكير...",
        "de": "Denke nach...",
    },
    "step_details": {
        "fr": "Lecture de la fiche et des avis...",
        "en": "Reading details and reviews...",
        "ar": "قراءة التفاصيل والتقييمات...",
        "de": "Details und Bewertungen werden gelesen...",
    },
    "search_missing_key": {
        "fr": "La recherche n'est pas configurée : ajoutez SERPAPI_API_KEY dans le fichier .env.",
        "en": "Search is not configured: add SERPAPI_API_KEY to the .env file.",
        "ar": "البحث غير مهيأ: أضف SERPAPI_API_KEY إلى ملف .env.",
        "de": "Die Suche ist nicht eingerichtet: SERPAPI_API_KEY in die .env-Datei eintragen.",
    },
    "search_error": {
        "fr": "La recherche en ligne a échoué. Vérifiez votre connexion, votre clé et votre quota SerpApi.",
        "en": "The online search failed. Check your connection, SerpApi key and quota.",
        "ar": "فشل البحث عبر الإنترنت. تحقق من الاتصال ومفتاح SerpApi والحصة.",
        "de": "Die Online-Suche ist fehlgeschlagen. Prüfen Sie Verbindung, SerpApi-Schlüssel und Kontingent.",
    },
    "search_no_results": {
        "fr": "Aucune offre trouvée pour cette recherche. Essayez d'autres mots.",
        "en": "No offers found for this search. Try other words.",
        "ar": "لم يتم العثور على عروض. جرّب كلمات أخرى.",
        "de": "Keine Angebote gefunden. Versuchen Sie andere Begriffe.",
    },
    "offline_no_credentials": {
        "fr": "Mode simplifié : je comprends des mots-clés, pas les phrases complexes. Ajoutez ANTHROPIC_API_KEY dans .env pour activer Claude.",
        "en": "Simplified mode: I understand keywords, not complex sentences. Add ANTHROPIC_API_KEY to .env to enable Claude.",
        "ar": "الوضع المبسط: أفهم الكلمات المفتاحية فقط. أضف ANTHROPIC_API_KEY إلى .env لتفعيل Claude.",
        "de": "Einfacher Modus: Ich verstehe Stichwörter, keine komplexen Sätze. ANTHROPIC_API_KEY in .env aktiviert Claude.",
    },
    "offline_auth": {
        "fr": "Claude a refusé la clé API. Réponse en mode simplifié ; vérifiez ANTHROPIC_API_KEY.",
        "en": "Claude rejected the API key. Simplified answer; check ANTHROPIC_API_KEY.",
        "ar": "رفض Claude مفتاح API. إجابة مبسطة؛ تحقق من ANTHROPIC_API_KEY.",
        "de": "Claude hat den API-Schlüssel abgelehnt. Einfache Antwort; prüfen Sie ANTHROPIC_API_KEY.",
    },
    "offline_rate_limit": {
        "fr": "Limite d'utilisation de Claude atteinte. Réponse en mode simplifié.",
        "en": "Claude usage limit reached. Simplified answer.",
        "ar": "تم بلوغ حد استخدام Claude. إجابة مبسطة.",
        "de": "Claude-Nutzungslimit erreicht. Einfache Antwort.",
    },
    "offline_connection": {
        "fr": "Claude est injoignable. Réponse en mode simplifié.",
        "en": "Claude cannot be reached. Simplified answer.",
        "ar": "تعذر الوصول إلى Claude. إجابة مبسطة.",
        "de": "Claude ist nicht erreichbar. Einfache Antwort.",
    },
    "offline_api_error": {
        "fr": "Claude a rencontré une erreur. Réponse en mode simplifié.",
        "en": "Claude ran into an error. Simplified answer.",
        "ar": "واجه Claude خطأ. إجابة مبسطة.",
        "de": "Bei Claude ist ein Fehler aufgetreten. Einfache Antwort.",
    },
    "details": {
        "fr": "Détails",
        "en": "Details",
        "ar": "التفاصيل",
        "de": "Details",
    },
    "add_favorite": {
        "fr": "Ajouter aux favoris",
        "en": "Add to favorites",
        "ar": "أضف إلى المفضلة",
        "de": "Zu Favoriten hinzufügen",
    },
    "remove_favorite": {
        "fr": "Retirer des favoris",
        "en": "Remove from favorites",
        "ar": "إزالة من المفضلة",
        "de": "Aus Favoriten entfernen",
    },
    "show_more": {
        "fr": "Voir plus ({n})",
        "en": "Show more ({n})",
        "ar": "عرض المزيد ({n})",
        "de": "Mehr anzeigen ({n})",
    },
    "no_image": {
        "fr": "Image non disponible",
        "en": "No image available",
        "ar": "الصورة غير متوفرة",
        "de": "Kein Bild verfügbar",
    },
    "cond_new": {
        "fr": "Neuf",
        "en": "New",
        "ar": "جديد",
        "de": "Neu",
    },
    "cond_refurbished": {
        "fr": "Reconditionné",
        "en": "Refurbished",
        "ar": "مجدد",
        "de": "Generalüberholt",
    },
    "cond_used": {
        "fr": "Occasion",
        "en": "Used",
        "ar": "مستعمل",
        "de": "Gebraucht",
    },
    "shipping_unknown": {
        "fr": "hors livraison",
        "en": "excl. shipping",
        "ar": "بدون الشحن",
        "de": "zzgl. Versand",
    },
    "other_sellers": {
        "fr": "Vendeurs",
        "en": "Sellers",
        "ar": "البائعون",
        "de": "Verkäufer",
    },
    "specs": {
        "fr": "Caractéristiques",
        "en": "Specifications",
        "ar": "المواصفات",
        "de": "Eigenschaften",
    },
    "details_unavailable": {
        "fr": "La fiche de ce produit n'est pas disponible pour le moment.",
        "en": "This product's details are not available right now.",
        "ar": "تفاصيل هذا المنتج غير متوفرة حالياً.",
        "de": "Die Details dieses Produkts sind derzeit nicht verfügbar.",
    },
    "analysis": {
        "fr": "Analyse détaillée",
        "en": "Detailed analysis",
        "ar": "تحليل مفصل",
        "de": "Detaillierte Analyse",
    },
    "pos_Best overall value": {
        "fr": "Meilleur choix",
        "en": "Best overall value",
        "ar": "أفضل قيمة",
        "de": "Bestes Gesamtangebot",
    },
    "pos_Budget option": {
        "fr": "Petit prix",
        "en": "Budget option",
        "ar": "الخيار الاقتصادي",
        "de": "Preistipp",
    },
    "pos_Best performance": {
        "fr": "Plus performant",
        "en": "Best performance",
        "ar": "أفضل أداء",
        "de": "Beste Leistung",
    },
    "rej_Budget exceeded": {
        "fr": "Budget dépassé",
        "en": "Budget exceeded",
        "ar": "تجاوز الميزانية",
        "de": "Budget überschritten",
    },
    "rej_RAM insufficient": {
        "fr": "RAM insuffisante",
        "en": "RAM insufficient",
        "ar": "ذاكرة غير كافية",
        "de": "Zu wenig RAM",
    },
    "rej_Storage insufficient": {
        "fr": "Stockage insuffisant",
        "en": "Storage insufficient",
        "ar": "تخزين غير كافٍ",
        "de": "Zu wenig Speicher",
    },
    "rej_Storage type mismatch": {
        "fr": "Type de stockage différent",
        "en": "Storage type mismatch",
        "ar": "نوع تخزين مختلف",
        "de": "Anderer Speichertyp",
    },
    "rej_Condition mismatch": {
        "fr": "État différent",
        "en": "Condition mismatch",
        "ar": "حالة مختلفة",
        "de": "Anderer Zustand",
    },
    "rej_Delivery not available": {
        "fr": "Livraison indisponible",
        "en": "Delivery not available",
        "ar": "التوصيل غير متاح",
        "de": "Lieferung nicht verfügbar",
    },
    "rej_Brand mismatch": {
        "fr": "Autre marque",
        "en": "Brand mismatch",
        "ar": "علامة تجارية مختلفة",
        "de": "Andere Marke",
    },
    "rej_Excluded brand": {
        "fr": "Marque exclue",
        "en": "Excluded brand",
        "ar": "علامة تجارية مستبعدة",
        "de": "Ausgeschlossene Marke",
    },
    "favorites": {
        "fr": "Favoris",
        "en": "Favorites",
        "ar": "المفضلة",
        "de": "Favoriten",
    },
    "no_favorites": {
        "fr": "Aucun favori. Cliquez sur le cœur d'un produit pour le garder ici.",
        "en": "No favorites yet. Click the heart on a product to keep it here.",
        "ar": "لا توجد مفضلات. انقر على القلب لحفظ منتج هنا.",
        "de": "Noch keine Favoriten. Klicken Sie auf das Herz eines Produkts.",
    },
    "favorite_price_note": {
        "fr": "Prix relevé le {date}. Vérifiez le prix actuel chez le vendeur.",
        "en": "Price recorded on {date}. Check the current price at the seller.",
        "ar": "السعر بتاريخ {date}. تحقق من السعر الحالي لدى البائع.",
        "de": "Preis vom {date}. Prüfen Sie den aktuellen Preis beim Verkäufer.",
    },
    "memory": {
        "fr": "Mémoire",
        "en": "Memory",
        "ar": "الذاكرة",
        "de": "Gedächtnis",
    },
    "memory_caption": {
        "fr": "Favoris, historique et préférences sont enregistrés sur cet ordinateur.",
        "en": "Favorites, history and preferences are stored on this computer.",
        "ar": "يتم حفظ المفضلة والسجل والتفضيلات على هذا الحاسوب.",
        "de": "Favoriten, Verlauf und Einstellungen werden auf diesem Computer gespeichert.",
    },
    "clear_memory": {
        "fr": "Tout effacer",
        "en": "Erase everything",
        "ar": "مسح الكل",
        "de": "Alles löschen",
    },
    "clear_confirm": {
        "fr": "Je confirme l'effacement des favoris, de l'historique et des préférences",
        "en": "I confirm erasing favorites, history and preferences",
        "ar": "أؤكد مسح المفضلة والسجل والتفضيلات",
        "de": "Ich bestätige das Löschen von Favoriten, Verlauf und Einstellungen",
    },
    "memory_cleared": {
        "fr": "Mémoire effacée.",
        "en": "Memory erased.",
        "ar": "تم مسح الذاكرة.",
        "de": "Gedächtnis gelöscht.",
    },
    "notes": {
        "fr": "Ce que l'assistant a retenu",
        "en": "What the assistant remembers",
        "ar": "ما يتذكره المساعد",
        "de": "Was sich der Assistent gemerkt hat",
    },
}


def t(key: str, lang: str = "fr", **kwargs) -> str:
    entry = T.get(key, {})
    text = entry.get(lang, entry.get("fr", key))
    if kwargs:
        text = text.format(**kwargs)
    return text


def init_session():
    """Ensure shared session state defaults exist on every page."""
    import streamlit as st

    from tools.memory_store import MemoryStore

    if "store" not in st.session_state:
        st.session_state.store = MemoryStore()
        st.session_state.lang = st.session_state.store.preferences().get("lang", "fr")
    st.session_state.setdefault("current_result", None)
    return st.session_state.lang


def lang_selector(sidebar_key: str = "lang_sel") -> str:
    """Render a language selector in the sidebar and return the active lang."""
    import streamlit as st

    lang = st.session_state.get("lang", "fr")
    st.markdown(f"**🌐 {t('language', lang)}**")
    names = list(LANGUAGES.keys())
    codes = list(LANGUAGES.values())
    idx = codes.index(lang) if lang in codes else 0
    chosen = st.selectbox(
        t("language", lang), names, index=idx,
        label_visibility="collapsed", key=sidebar_key,
    )
    new_lang = LANGUAGES[chosen]
    if new_lang != lang:
        st.session_state.lang = new_lang
        st.session_state.store.set_preferences({"lang": new_lang})
        st.rerun()
    return new_lang


SHARED_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');
html, body, [class*="css"] { font-family: 'Inter', sans-serif; }
.block-container { max-width: 1200px; padding-top: 3.5rem; }
.stat-card {
    background: white; border: 1px solid #e2e8f0; border-radius: 12px;
    padding: 1rem; text-align: center; min-height: 140px;
    display: flex; flex-direction: column; justify-content: center;
}
.stat-value { font-size: clamp(1.3rem, 3vw, 1.8rem); font-weight: 700; color: #2b6cb0; }
.stat-label { font-size: 0.78rem; color: #718096; margin-top: 0.3rem; }
.product-img {
    height: 170px; background: white; border-radius: 10px; margin-bottom: 0.6rem;
    display: flex; align-items: center; justify-content: center; overflow: hidden;
    color: #718096; font-size: 0.8rem; text-align: center;
}
.product-img img { max-width: 100%; max-height: 100%; object-fit: contain; }
.product-badges { min-height: 1.6rem; }
.badge {
    display: inline-block; padding: 1px 8px; border-radius: 8px; margin-inline-end: 4px;
    font-size: 0.72rem; font-weight: 600; background: #ebf4ff; color: #1a365d;
}
.badge-rank { background: #2b6cb0; color: white; }
.product-name {
    font-weight: 600; line-height: 1.3; height: 2.6em; margin: 0.3rem 0;
    display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden;
}
.product-price { font-size: 1.25rem; font-weight: 700; }
.product-meta { font-size: 0.8rem; opacity: 0.75; min-height: 1.3em; }
footer { visibility: hidden; }
section[data-testid="stSidebar"] > div {
    background: linear-gradient(180deg, #f7fafc 0%, #edf2f7 100%);
}
@media (max-width: 768px) {
    .block-container { padding: 3.5rem 0.8rem 1rem !important; }
}
</style>
"""


def apply_rtl(lang: str):
    """Add RTL CSS for Arabic."""
    import streamlit as st

    if lang == "ar":
        st.markdown(
            '<style>.block-container,[data-testid="stDialog"]{direction:rtl;text-align:right;}</style>',
            unsafe_allow_html=True,
        )
