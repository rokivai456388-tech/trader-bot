QXAI - APK বানানো (Android Studio ছাড়া)

০) build-apk.yml ফাইলটা GitHub-এ .github/workflows/build-apk.yml নামে সরিয়ে রাখুন (Add file -> Create new file)। Run workflow-এর সময় url ঘরে আপনার Railway লিংক দিন, তাহলে APK-তে AI নিজে চালু থাকবে।
১) GitHub-এ নতুন repository বানান, এই পুরো ফোল্ডারের ফাইলগুলো (.github সহ) upload করুন।
২) Repository -> Actions -> "Build APK" -> Run workflow। ৫-১০ মিনিট পর Artifacts থেকে QXAI-apk নামিয়ে (zip খুলে app-debug.apk) ফোনে install করুন।
৩) backend/ ফোল্ডার Render বা Railway-তে deploy করুন (HTTPS লাগবে)। Environment-এ ANTHROPIC_API_KEY আর QXAI_TOKEN দিন।
৪) ফোনে QXAI খুলুন, password 1234, Settings-এ server URL ও token দিন।

ব্যবহার: Start Screen Share -> অনুমতি দিন -> Quotex খুলুন। ফোন split-screen (এক পাশে QXAI, অন্য পাশে Quotex) করলে সবচেয়ে ভালো চলে।

AI চালু করতে (server ছাড়া): console.anthropic.com -> Billing-এ credit দিন -> API Keys -> Create key -> কপি করে অ্যাপের Settings-এর "Anthropic API key" ঘরে বসান।

ফ্লোটিং স্ট্যাটাস (Quotex-এর উপরে): প্রথমবার Start Screen Share চাপলে ফোনের সেটিংস খুলবে। সেখানে QXAI-এর জন্য "অন্য অ্যাপের উপরে দেখান" চালু করে অ্যাপে ফিরে আসুন। চার্ট এলাকা (Set chart area) ওই স্ট্যাটাস বারের নিচ থেকে শুরু করুন।
