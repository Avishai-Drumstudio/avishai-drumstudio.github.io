// הגדרות החיבור ל-Firebase (אינן סודיות — האבטחה נעשית בכללי Firestore)
window.FIREBASE_CONFIG = {
  apiKey: "AIzaSyDt-eJhu5tcUdG79x-JqVFXgYt7fVO4r-o",
  authDomain: "studio-manager-7eb85.firebaseapp.com",
  projectId: "studio-manager-7eb85",
  storageBucket: "studio-manager-7eb85.firebasestorage.app",
  messagingSenderId: "196522008239",
  appId: "1:196522008239:web:9b2f34c16155c8d327fe5a"
};
// בעלי האפליקציה: נכנסים תמיד ומאשרים חברים (ההרשאה האמיתית בכללי Firestore)
window.STUDIO_OWNERS = ['avishy407@gmail.com', 'yasharulpan@gmail.com'];
// OAuth client (Google Cloud → Credentials → Web client) — לחיבור ליומן גוגל דרך חלון ההתחברות של גוגל
window.GOOGLE_CLIENT_ID = '196522008239-2ncgd0fmjbmla2j6lteranivnso2q139.apps.googleusercontent.com';
// חיבור ליומן בהפניה (בלי חלונות קופצים). הכתובת https://avishai-drumstudio.github.io/studio/ רשומה ב-Authorized redirect URIs
window.GCAL_REDIRECT = true;
// גיליון "Studio Manager – מזכירה" בדרייב של yasharulpan (לשוניות: נתונים · בקשות)
window.SM_SHEET_ID = '17kzVTPQ9-XUDaNyMEeFrpB0UEYv66DFhmF-h1fhsz7o';
// השרת הקבוע ליומן ולמזכירה (tools/studio). ריק = כבוי, והאפליקציה עובדת בשיטה הקודמת
window.STUDIO_SERVER = 'https://136-65-9-238.sslip.io/studio';
