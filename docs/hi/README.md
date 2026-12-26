<div align="center">

# 🧠 एकाग्र (Ekagra)

[Read in English](../../README.md)

**स्कूली विद्यार्थियों के लिए 3D प्रिंटर से बना ओपन सोर्स EEG हेडसेट और एकाग्रता का अभ्यास कराने वाला खेल।**

ESP32-S3 + BioAmp EXG Pill · अपने वाई-फ़ाई पर डेटा भेजता है · ऐप फ़ोन के किसी भी ब्राउज़र में चलता है · ऐप इंस्टॉल करने, इंटरनेट या क्लाउड की ज़रूरत नहीं

**[🌐 वेबसाइट](https://thegradlew-official.github.io/ekagra/) · [▶ ऐप आज़माएँ (डेमो)](https://thegradlew-official.github.io/ekagra/app/) · [🧊 3D मॉडल](https://thegradlew-official.github.io/ekagra/viewer/)**

[![CI](https://github.com/Thegradlew-official/ekagra/actions/workflows/ci.yml/badge.svg)](https://github.com/Thegradlew-official/ekagra/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](../../LICENSE)
[![PRs welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](../../CONTRIBUTING.md)
[![Good first issues](https://img.shields.io/github/issues/Thegradlew-official/ekagra/good%20first%20issue?label=good%20first%20issues)](https://github.com/Thegradlew-official/ekagra/labels/good%20first%20issue)

<img src="../images/v3-02-front.png" width="48%"> <img src="../images/app-report-test.png" width="30%">

</div>

---

## एकाग्र क्या है?

**एकाग्र** छोटे-छोटे खेलों की मदद से विद्यार्थियों को यह समझने और अभ्यास करने का मौका देता है कि वे अपना ध्यान कैसे केंद्रित करते हैं।

1. त्वचा पर चिपकने वाले तीन जेल पैड से EEG का एक चैनल रिकॉर्ड होता है। एक पैड माथे पर और एक-एक पैड दोनों कानों के पीछे लगता है।
2. BioAmp EXG Pill इस सिग्नल को बढ़ाता है और ESP32-S3 हर सेकंड इसके 250 सैंपल लेता है।
3. ESP32 अपना वाई-फ़ाई नेटवर्क बनाता है। फ़ोन इसी नेटवर्क पर ऐप खोलता है।
4. फ़ोन सिग्नल को फ़िल्टर करता है और मस्तिष्क की तरंगों के अलग-अलग फ़्रीक्वेंसी बैंड की शक्ति मापता है। आराम की स्थिति में उसी विद्यार्थी की रीडिंग से तुलना करके ऐप **फ़ोकस स्कोर** निकालता है।
5. विद्यार्थी 1–2 मिनट के लिए **Blink Glider** या **Focus Flight** खेलते हैं। फिर उन्हें एक **रिपोर्ट कार्ड** मिलता है।

## किस फ़ोल्डर में क्या है?

| फ़ोल्डर | सामग्री |
|---|---|
| [`firmware/`](../../firmware) | ESP32-S3 के लिए मुख्य वाई-फ़ाई फ़र्मवेयर, बेंच पर परीक्षण के लिए USB संस्करण और पैड की स्थिति जाँचने वाले स्केच |
| [`app/`](../../app) | विद्यार्थियों के लिए ऐप (एक HTML फ़ाइल) और USB से परीक्षण के लिए डैशबोर्ड |
| [`hardware/`](../../hardware) | प्रिंट करने के लिए 11 STL भाग, पैरामीट्रिक Blender CAD मॉडल, 3D व्यूअर और ज़रूरी सामान की सूची |
| [`docs/`](..) | 16 पन्नों की मार्गदर्शिका (PDF), सिस्टम की बनावट और चित्र |
| [`core/`](../../core) | रिकॉर्डिंग और ऑफ़लाइन विश्लेषण के लिए वैकल्पिक Python टूलकिट |
| [`tools/`](../../tools) | सहायक स्क्रिप्ट, जैसे ऐप को फ़र्मवेयर में शामिल करने की स्क्रिप्ट |

## शुरुआत कैसे करें

**बिना हार्डवेयर के ऐप आज़माएँ।** ब्राउज़र में [`app/ekagra_app.html`](../../app/ekagra_app.html) खोलें और **Try demo mode** पर टैप करें।

**हेडसेट बनाएँ**

1. [`hardware/stl/`](../../hardware/stl) में दिए गए भाग प्रिंट करें। लगभग 150 ग्राम PETG लगेगा। सपोर्ट की ज़रूरत नहीं है।
2. Pill को ESP32-S3 से इस तरह जोड़ें — VCC → 3V3, GND → GND, OUT → GPIO4।
3. Arduino IDE में **ESP32S3 Dev Module** बोर्ड चुनें और [`firmware/ekagra_wifi/ekagra_wifi.ino`](../../firmware/ekagra_wifi/ekagra_wifi.ino) अपलोड करें।
4. पावर बैंक से हेडसेट को बिजली दें। फ़ोन को **Ekagra-XXXX** वाई-फ़ाई नेटवर्क से जोड़ें (पासवर्ड `ekagra123`) और **http://192.168.4.1** खोलें।

पूरी प्रक्रिया [मार्गदर्शिका](../handbook/Ekagra_Handbook.pdf) में दी गई है।

**Python टूलकिट**

```bash
cd core && pip install -e ".[dev]"
ekagra demo --state focused
```

## फ़ोकस स्कोर कैसे निकलता है?

ऐप सिग्नल को फ़िल्टर करता है (1–45 Hz, 50/100 Hz नॉच फ़िल्टर)। फिर हर 250 मिलीसेकंड में 256-पॉइंट FFT से अलग-अलग बैंड की शक्ति निकालता है। फ़ोकस इंडेक्स का सूत्र है log(β / (θ + α))। ऐप इसकी तुलना विद्यार्थी की अपनी शुरुआती रीडिंग से करके 0 से 100 तक का स्कोर देता है। इसमें 50 उस विद्यार्थी का सामान्य स्तर है। पलक झपकने, जबड़ा भींचने या सिग्नल में शोर की वजह से प्रभावित समय के हिस्से गणना में शामिल नहीं होते।

अधिक जानकारी के लिए [app/README.md](../../app/README.md) पढ़ें।

## योगदान कैसे दें

फ़र्मवेयर, वेब, Python, 3D डिज़ाइन, विद्यार्थियों के साथ परीक्षण और अनुवाद में आपका योगदान स्वागतयोग्य है।

1. [CONTRIBUTING.md](../../CONTRIBUTING.md) पढ़ें।
2. शुरुआत के लिए कोई [`good first issue`](https://github.com/Thegradlew-official/ekagra/labels/good%20first%20issue) चुनें।
3. [Discussions](https://github.com/Thegradlew-official/ekagra/discussions) में अपना परिचय दें।

आगे की योजनाओं के लिए [ROADMAP](../../ROADMAP.md) देखें।

## सुरक्षा

- जब किसी के शरीर पर पैड लगे हों, तो हेडसेट **सिर्फ़ पावर बैंक से चलाएँ**। पहने हुए हेडसेट को ऐसे कंप्यूटर से कभी न जोड़ें जो सीधे बिजली के सॉकेट से चल रहा हो या चार्ज हो रहा हो।
- हर व्यक्ति के लिए नए जेल पैड इस्तेमाल करें। त्वचा में जलन होने पर इस्तेमाल रोक दें।
- यह सीखने के लिए बनाया गया खेल और प्रोटोटाइप है। **यह कोई चिकित्सा उपकरण नहीं है।** स्कोर हर विद्यार्थी के अपने सामान्य स्तर के सापेक्ष है और सिर्फ़ प्रोत्साहन के लिए है।

## लाइसेंस

[MIT](../../LICENSE) © TheGradleW · [thegradlew.com](https://thegradlew.com)
