/* Shared by the public registration form (/pages/thirumanam.html) and the broker console (admin/matrimony.html):
   star and rasi names, birth places with coordinates, the profile form definition and photo resizing. */
(() => {
  const RASIS = {
    ta: ['மேஷம்', 'ரிஷபம்', 'மிதுனம்', 'கடகம்', 'சிம்மம்', 'கன்னி', 'துலாம்', 'விருச்சிகம்', 'தனுசு', 'மகரம்', 'கும்பம்', 'மீனம்'],
    en: ['Mesham', 'Rishabam', 'Mithunam', 'Kadagam', 'Simmam', 'Kanni', 'Thulam', 'Viruchigam', 'Dhanusu', 'Magaram', 'Kumbam', 'Meenam']
  };
  const STARS = {
    ta: ['அசுவினி', 'பரணி', 'கார்த்திகை', 'ரோகிணி', 'மிருகசீரிடம்', 'திருவாதிரை', 'புனர்பூசம்', 'பூசம்', 'ஆயில்யம்', 'மகம்', 'பூரம்', 'உத்திரம்', 'அஸ்தம்', 'சித்திரை', 'சுவாதி', 'விசாகம்', 'அனுஷம்', 'கேட்டை', 'மூலம்', 'பூராடம்', 'உத்திராடம்', 'திருவோணம்', 'அவிட்டம்', 'சதயம்', 'பூரட்டாதி', 'உத்திரட்டாதி', 'ரேவதி'],
    en: ['Aswini', 'Bharani', 'Karthigai', 'Rohini', 'Mirugasirisham', 'Thiruvathirai', 'Punarpusam', 'Pusam', 'Ayilyam', 'Magam', 'Puram', 'Uthiram', 'Hastham', 'Chithirai', 'Swathi', 'Visakam', 'Anusham', 'Kettai', 'Moolam', 'Puradam', 'Uthiradam', 'Thiruvonam', 'Avittam', 'Sathayam', 'Purattathi', 'Uthirattathi', 'Revathi']
  };
  // A star spans 4 padas of 3°20′; a rasi holds 9 padas, so some stars sit in two rasis.
  const starsForRasi = rasi => [...Array(27).keys()].filter(star => [0, 1, 2, 3].some(pada => Math.floor((star * 4 + pada) / 9) === rasi));
  const rasiLabel = index => index === null || index === undefined ? '' : `${RASIS.en[index]} · ${RASIS.ta[index]}`;
  const starLabel = index => index === null || index === undefined ? '' : `${STARS.en[index]} · ${STARS.ta[index]}`;

  // [English, Tamil, latitude, longitude, timezone, district/state]. District headquarters are close enough for
  // natchathiram; lagnam moves about 4 minutes per degree, so brokers can refine coordinates for exact charts.
  const PLACES = [
    ['Chennai', 'சென்னை', 13.0827, 80.2707, 'Asia/Kolkata', 'Chennai'],
    ['Coimbatore', 'கோயம்புத்தூர்', 11.0168, 76.9558, 'Asia/Kolkata', 'Coimbatore'],
    ['Madurai', 'மதுரை', 9.9252, 78.1198, 'Asia/Kolkata', 'Madurai'],
    ['Tiruchirappalli', 'திருச்சி', 10.7905, 78.7047, 'Asia/Kolkata', 'Tiruchirappalli'],
    ['Salem', 'சேலம்', 11.6643, 78.146, 'Asia/Kolkata', 'Salem'],
    ['Tirunelveli', 'திருநெல்வேலி', 8.7139, 77.7567, 'Asia/Kolkata', 'Tirunelveli'],
    ['Erode', 'ஈரோடு', 11.341, 77.7172, 'Asia/Kolkata', 'Erode'],
    ['Tiruppur', 'திருப்பூர்', 11.1085, 77.3411, 'Asia/Kolkata', 'Tiruppur'],
    ['Vellore', 'வேலூர்', 12.9165, 79.1325, 'Asia/Kolkata', 'Vellore'],
    ['Thanjavur', 'தஞ்சாவூர்', 10.787, 79.1378, 'Asia/Kolkata', 'Thanjavur'],
    ['Thoothukudi', 'தூத்துக்குடி', 8.7642, 78.1348, 'Asia/Kolkata', 'Thoothukudi'],
    ['Nagercoil', 'நாகர்கோவில்', 8.1833, 77.4119, 'Asia/Kolkata', 'Kanniyakumari'],
    ['Dindigul', 'திண்டுக்கல்', 10.3624, 77.9695, 'Asia/Kolkata', 'Dindigul'],
    ['Karur', 'கரூர்', 10.9601, 78.0766, 'Asia/Kolkata', 'Karur'],
    ['Namakkal', 'நாமக்கல்', 11.2189, 78.1674, 'Asia/Kolkata', 'Namakkal'],
    ['Cuddalore', 'கடலூர்', 11.748, 79.7714, 'Asia/Kolkata', 'Cuddalore'],
    ['Viluppuram', 'விழுப்புரம்', 11.9401, 79.4861, 'Asia/Kolkata', 'Viluppuram'],
    ['Kallakurichi', 'கள்ளக்குறிச்சி', 11.738, 78.9639, 'Asia/Kolkata', 'Kallakurichi'],
    ['Kancheepuram', 'காஞ்சிபுரம்', 12.8342, 79.7036, 'Asia/Kolkata', 'Kancheepuram'],
    ['Chengalpattu', 'செங்கல்பட்டு', 12.6921, 79.9766, 'Asia/Kolkata', 'Chengalpattu'],
    ['Tiruvallur', 'திருவள்ளூர்', 13.1439, 79.9086, 'Asia/Kolkata', 'Tiruvallur'],
    ['Tiruvannamalai', 'திருவண்ணாமலை', 12.2253, 79.0747, 'Asia/Kolkata', 'Tiruvannamalai'],
    ['Ranipet', 'ராணிப்பேட்டை', 12.9224, 79.3326, 'Asia/Kolkata', 'Ranipet'],
    ['Tirupathur', 'திருப்பத்தூர்', 12.4955, 78.5678, 'Asia/Kolkata', 'Tirupathur'],
    ['Krishnagiri', 'கிருஷ்ணகிரி', 12.5186, 78.2137, 'Asia/Kolkata', 'Krishnagiri'],
    ['Hosur', 'ஓசூர்', 12.7409, 77.8253, 'Asia/Kolkata', 'Krishnagiri'],
    ['Dharmapuri', 'தருமபுரி', 12.1211, 78.1582, 'Asia/Kolkata', 'Dharmapuri'],
    ['Pudukkottai', 'புதுக்கோட்டை', 10.3797, 78.8205, 'Asia/Kolkata', 'Pudukkottai'],
    ['Karaikudi', 'காரைக்குடி', 10.0731, 78.7732, 'Asia/Kolkata', 'Sivaganga'],
    ['Sivaganga', 'சிவகங்கை', 9.8433, 78.4809, 'Asia/Kolkata', 'Sivaganga'],
    ['Ramanathapuram', 'ராமநாதபுரம்', 9.3639, 78.8395, 'Asia/Kolkata', 'Ramanathapuram'],
    ['Virudhunagar', 'விருதுநகர்', 9.568, 77.9624, 'Asia/Kolkata', 'Virudhunagar'],
    ['Sivakasi', 'சிவகாசி', 9.4533, 77.8024, 'Asia/Kolkata', 'Virudhunagar'],
    ['Rajapalayam', 'ராஜபாளையம்', 9.4515, 77.5539, 'Asia/Kolkata', 'Virudhunagar'],
    ['Theni', 'தேனி', 10.0104, 77.4768, 'Asia/Kolkata', 'Theni'],
    ['Tenkasi', 'தென்காசி', 8.9594, 77.3161, 'Asia/Kolkata', 'Tenkasi'],
    ['Kovilpatti', 'கோவில்பட்டி', 9.1717, 77.8697, 'Asia/Kolkata', 'Thoothukudi'],
    ['Perambalur', 'பெரம்பலூர்', 11.2342, 78.8807, 'Asia/Kolkata', 'Perambalur'],
    ['Ariyalur', 'அரியலூர்', 11.1401, 79.0786, 'Asia/Kolkata', 'Ariyalur'],
    ['Kumbakonam', 'கும்பகோணம்', 10.9617, 79.3881, 'Asia/Kolkata', 'Thanjavur'],
    ['Mayiladuthurai', 'மயிலாடுதுறை', 11.1018, 79.6521, 'Asia/Kolkata', 'Mayiladuthurai'],
    ['Nagapattinam', 'நாகப்பட்டினம்', 10.7672, 79.8449, 'Asia/Kolkata', 'Nagapattinam'],
    ['Tiruvarur', 'திருவாரூர்', 10.7661, 79.6344, 'Asia/Kolkata', 'Tiruvarur'],
    ['Ooty', 'ஊட்டி', 11.4102, 76.695, 'Asia/Kolkata', 'Nilgiris'],
    ['Pollachi', 'பொள்ளாச்சி', 10.6589, 77.0085, 'Asia/Kolkata', 'Coimbatore'],
    ['Palani', 'பழனி', 10.4497, 77.5207, 'Asia/Kolkata', 'Dindigul'],
    ['Puducherry', 'புதுச்சேரி', 11.9416, 79.8083, 'Asia/Kolkata', 'Puducherry'],
    ['Karaikal', 'காரைக்கால்', 10.9254, 79.838, 'Asia/Kolkata', 'Karaikal'],
    ['Bengaluru', 'பெங்களூரு', 12.9716, 77.5946, 'Asia/Kolkata', 'Bengaluru'],
    ['Hyderabad', 'ஹைதராபாத்', 17.385, 78.4867, 'Asia/Kolkata', 'Hyderabad'],
    ['Mumbai', 'மும்பை', 19.076, 72.8777, 'Asia/Kolkata', 'Mumbai'],
    ['Delhi', 'டெல்லி', 28.6139, 77.209, 'Asia/Kolkata', 'Delhi'],
    ['Thiruvananthapuram', 'திருவனந்தபுரம்', 8.5241, 76.9366, 'Asia/Kolkata', 'Thiruvananthapuram'],
    ['Kochi', 'கொச்சி', 9.9312, 76.2673, 'Asia/Kolkata', 'Ernakulam'],
    ['Colombo', 'கொழும்பு', 6.9271, 79.8612, 'Asia/Colombo', 'Sri Lanka'],
    ['Jaffna', 'யாழ்ப்பாணம்', 9.6615, 80.0255, 'Asia/Colombo', 'Sri Lanka'],
    ['Singapore', 'சிங்கப்பூர்', 1.3521, 103.8198, 'Asia/Singapore', 'Singapore'],
    ['Kuala Lumpur', 'கோலாலம்பூர்', 3.139, 101.6869, 'Asia/Kuala_Lumpur', 'Malaysia'],
    ['Dubai', 'துபாய்', 25.2048, 55.2708, 'Asia/Dubai', 'UAE'],
    ['London', 'லண்டன்', 51.5074, -0.1278, 'Europe/London', 'UK'],
    ['New York', 'நியூயார்க்', 40.7128, -74.006, 'America/New_York', 'USA'],
    ['Toronto', 'டொராண்டோ', 43.6532, -79.3832, 'America/Toronto', 'Canada']
  ];
  const ALIASES = { madras: 'Chennai', kovai: 'Coimbatore', trichy: 'Tiruchirappalli', tiruchi: 'Tiruchirappalli', nellai: 'Tirunelveli', tuticorin: 'Thoothukudi', tanjore: 'Thanjavur', pondicherry: 'Puducherry', pondy: 'Puducherry', bangalore: 'Bengaluru', kanyakumari: 'Nagercoil', kanniyakumari: 'Nagercoil', villupuram: 'Viluppuram', kanchipuram: 'Kancheepuram', trivandrum: 'Thiruvananthapuram', cochin: 'Kochi', udhagamandalam: 'Ooty', 'கோவை': 'Coimbatore', 'நெல்லை': 'Tirunelveli', 'தஞ்சை': 'Thanjavur' };
  const TN_DISTRICTS = ['Ariyalur', 'Chengalpattu', 'Chennai', 'Coimbatore', 'Cuddalore', 'Dharmapuri', 'Dindigul', 'Erode', 'Kallakurichi', 'Kancheepuram', 'Kanniyakumari', 'Karur', 'Krishnagiri', 'Madurai', 'Mayiladuthurai', 'Nagapattinam', 'Namakkal', 'Nilgiris', 'Perambalur', 'Pudukkottai', 'Ramanathapuram', 'Ranipet', 'Salem', 'Sivaganga', 'Tenkasi', 'Thanjavur', 'Theni', 'Thoothukudi', 'Tiruchirappalli', 'Tirunelveli', 'Tirupathur', 'Tiruppur', 'Tiruvallur', 'Tiruvannamalai', 'Tiruvarur', 'Vellore', 'Viluppuram', 'Virudhunagar'];
  const squash = value => String(value || '').toLowerCase().replace(/[\s.,()-]/g, '');
  function findPlace(text) {
    const key = squash(text);
    if (!key) return null;
    const alias = Object.entries(ALIASES).find(([name]) => key === squash(name) || key.startsWith(squash(name)));
    const english = alias ? alias[1] : null;
    return PLACES.find(place => place[0] === english)
      || PLACES.find(place => squash(place[0]) === key || squash(place[1]) === key)
      || PLACES.find(place => key.startsWith(squash(place[0])) || key.startsWith(squash(place[1])))
      || null;
  }

  const LABELS = {
    gender: { groom: 'Mappillai · மாப்பிள்ளை', bride: 'Manapen · மணப்பெண்' },
    status: { pending: 'Review pending', active: 'Active', on_hold: 'On hold', engaged: 'Nichayam aachu', married: 'Married', rejected: 'Rejected' },
    marital_status: { never_married: 'Never married · முதல் திருமணம்', divorced: 'Divorced · விவாகரத்து', widowed: 'Widowed · துணையை இழந்தவர்', awaiting_divorce: 'Awaiting divorce' },
    dosham: { unknown: "Don't know · தெரியவில்லை", no: 'No · இல்லை', yes: 'Yes · உண்டு' },
    // A dosham worked out from birth details is a pointer, not a verdict: families should confirm with their astrologer.
    calculated: { yes: 'May be · இருக்கலாம் — confirm with astrologer', no: 'Likely no · calculated — confirm with astrologer' },
    calculatedShort: { yes: 'May be (calculated)', no: 'Likely no (calculated)' },
    employment_type: { government: 'Government job · அரசு வேலை', private: 'Private job · தனியார்', business: 'Business · தொழில்', self_employed: 'Self-employed / Professional', abroad: 'Working abroad · வெளிநாடு', not_working: 'Not working · வேலையில்லை' },
    family_type: { nuclear: 'Nuclear family · தனிக் குடும்பம்', joint: 'Joint family · கூட்டுக் குடும்பம்' },
    medical_check_pref: { required: 'Required for both sides · இருவருக்கும் அவசியம்', preferred: 'Preferred · விருப்பம்', not_needed: 'Not needed · தேவையில்லை' },
    medical_result: { normal: 'Normal / Negative', abnormal: 'Abnormal / Positive' }
  };
  const options = map => Object.entries(map);
  const BLOOD_GROUPS = ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-'];
  // [key, label, gender it applies to (null = both)]. Keys match the API's medical_results.
  const MEDICAL_TESTS = [
    ['hiv', 'HIV 1 & 2', null], ['hbsag', 'Hepatitis B (HBsAg)', null], ['hcv', 'Hepatitis C (HCV)', null], ['vdrl', 'VDRL (Syphilis)', null],
    ['thalassemia', 'Thalassemia (Hb electrophoresis)', null], ['sickle_cell', 'Sickle cell', null], ['haemoglobin', 'Haemoglobin / CBC', null],
    ['blood_sugar', 'Blood sugar (HbA1c)', null], ['thyroid', 'Thyroid (TSH)', null], ['kidney', 'Kidney function (creatinine)', null],
    ['liver', 'Liver function (LFT)', null], ['semen', 'Semen analysis', 'groom'], ['amh', 'Egg count (AMH)', 'bride'], ['pcod', 'PCOD / PCOS scan', 'bride']
  ];
  // Done tests as [label, result] in a fixed order; a missing result means the test was not done.
  const medicalRows = profile => MEDICAL_TESTS.filter(([key]) => profile.medical_results?.[key])
    .map(([key, label]) => [label, LABELS.medical_result[profile.medical_results[key]] || '']);
  const SUGGEST = {
    religion: ['Hindu', 'Christian', 'Muslim', 'Jain'],
    mother_tongue: ['Tamil', 'Telugu', 'Kannada', 'Malayalam', 'Sourashtra', 'Urdu'],
    contact_relation: ['Father', 'Mother', 'Self', 'Brother', 'Sister', 'Uncle', 'Relative'],
    education: ['10th', '12th', 'Diploma', 'B.A', 'B.Sc', 'B.Com', 'BBA', 'BCA', 'B.E', 'B.Tech', 'MBBS', 'BDS', 'B.Pharm', 'Nursing', 'LLB', 'CA', 'M.A', 'M.Sc', 'M.Com', 'MBA', 'MCA', 'M.E', 'M.Tech', 'MD / MS', 'PhD'],
    state: ['Tamil Nadu', 'Puducherry', 'Karnataka', 'Kerala', 'Andhra Pradesh', 'Telangana', 'Maharashtra', 'Delhi'],
    country: ['India', 'Sri Lanka', 'Singapore', 'Malaysia', 'UAE', 'Saudi Arabia', 'Qatar', 'UK', 'USA', 'Canada', 'Australia'],
    district: TN_DISTRICTS
  };

  // Form sections shared by both pages. `admin: true` fields only show in the console; `half` places two per row on wide screens.
  const SECTIONS = [
    { id: 'basic', title: 'Basic details', ta: 'அடிப்படை விவரம்', fields: [
      { name: 'gender', label: 'Registering for · யாருக்கு?', type: 'choice', options: options(LABELS.gender), required: true, value: 'groom',
        images: { groom: '/assets/matrimony-groom.svg', bride: '/assets/matrimony-bride.svg' }, help: 'Tap to change · மாற்ற தொடவும்' },
      { name: 'full_name', label: 'Full name · முழுப் பெயர்', required: true, max: 120 },
      { name: 'date_of_birth', label: 'Date of birth · பிறந்த தேதி', type: 'date', required: true, half: true },
      { name: 'height_cm', label: 'Height (cm) · உயரம்', type: 'number', min: 120, max: 220, half: true, help: 'e.g. 165 cm = 5 ft 5 in' },
      { name: 'marital_status', label: 'Marital status · திருமண நிலை', type: 'select', options: options(LABELS.marital_status), half: true },
      { name: 'religion', label: 'Religion · மதம்', suggest: 'religion', half: true },
      { name: 'caste', label: 'Caste · சாதி', half: true, max: 80 },
      { name: 'sub_caste', label: 'Sub-caste · உட்பிரிவு', half: true, max: 80 },
      { name: 'gothram', label: 'Gothram / Kootam · கோத்திரம் / கூட்டம்', half: true, max: 80 },
      { name: 'kula_deivam', label: 'Kula deivam · குலதெய்வம்', half: true, max: 120 },
      { name: 'mother_tongue', label: 'Mother tongue · தாய்மொழி', suggest: 'mother_tongue', half: true }
    ] },
    { id: 'jathagam', title: 'Jathagam', ta: 'ஜாதகம்', help: 'Birth time and place irundha natchathiram, rasi, lagnam automatic-aa calculate aagum. Jathagam already irundha natchathiram & rasi select pannunga. Dosham jathagathula irundha mattum Yes/No podunga; theriyala-na "Don\'t know" vidunga — calculate panni "may be, astrologer kitta confirm pannunga"-nu kaatuvom.', fields: [
      { name: 'birth_time', label: 'Birth time · பிறந்த நேரம்', type: 'time', half: true },
      { name: 'birth_place', label: 'Birth place · பிறந்த ஊர்', type: 'place', half: true, max: 160, help: 'Type the town; pick the nearest district if not listed.' },
      { name: 'birth_latitude', label: 'Latitude', type: 'number', step: 'any', min: -90, max: 90, admin: true, third: true },
      { name: 'birth_longitude', label: 'Longitude', type: 'number', step: 'any', min: -180, max: 180, admin: true, third: true },
      { name: 'birth_timezone', label: 'Timezone', admin: true, third: true, placeholder: 'Asia/Kolkata' },
      { name: 'rasi', label: 'Rasi · ராசி', type: 'rasi', half: true },
      { name: 'nakshatra', label: 'Natchathiram · நட்சத்திரம்', type: 'star', half: true },
      { name: 'pada', label: 'Paadham · பாதம்', type: 'select', options: [['1', '1'], ['2', '2'], ['3', '3'], ['4', '4']], blank: true, half: true },
      { name: 'lagnam', label: 'Lagnam · லக்னம்', type: 'rasi', half: true },
      { name: 'chevvai_dosham', label: 'Chevvai dosham · செவ்வாய் தோஷம்', type: 'select', options: options(LABELS.dosham), half: true },
      { name: 'rahu_ketu_dosham', label: 'Rahu-Ketu dosham · ராகு-கேது தோஷம்', type: 'select', options: options(LABELS.dosham), half: true }
    ] },
    { id: 'career', title: 'Education & job', ta: 'படிப்பு & வேலை', fields: [
      { name: 'education', label: 'Education · படிப்பு', suggest: 'education', half: true, max: 160 },
      { name: 'occupation', label: 'Job / Business · வேலை', half: true, max: 160, placeholder: 'e.g. Software engineer at TCS' },
      { name: 'employment_type', label: 'Job type · வேலை வகை', type: 'select', options: options(LABELS.employment_type), blank: true, half: true },
      { name: 'monthly_income', label: 'Monthly income (₹) · மாத வருமானம்', type: 'number', min: 0, half: true },
      { name: 'work_location', label: 'Work location · வேலை செய்யும் இடம்', half: true, max: 120 }
    ] },
    { id: 'family', title: 'Family & native', ta: 'குடும்பம் & சொந்த ஊர்', fields: [
      { name: 'father_name', label: "Father's name · தந்தை பெயர்", half: true },
      { name: 'father_occupation', label: "Father's job · தந்தை வேலை", half: true },
      { name: 'mother_name', label: "Mother's name · தாய் பெயர்", half: true },
      { name: 'mother_occupation', label: "Mother's job · தாய் வேலை", half: true },
      { name: 'siblings', label: 'Brothers & sisters · உடன்பிறந்தோர்', type: 'textarea', placeholder: 'e.g. 1 elder brother (married), 1 younger sister' },
      { name: 'family_type', label: 'Family type', type: 'select', options: options(LABELS.family_type), blank: true, half: true },
      { name: 'native_place', label: 'Native place · சொந்த ஊர்', half: true },
      { name: 'city', label: 'Living in (town) · வசிக்கும் ஊர்', half: true },
      { name: 'district', label: 'District · மாவட்டம்', suggest: 'district', half: true },
      { name: 'state', label: 'State · மாநிலம்', suggest: 'state', half: true, value: 'Tamil Nadu' },
      { name: 'country', label: 'Country · நாடு', suggest: 'country', half: true, value: 'India' },
      { name: 'assets', label: 'Property / assets · சொத்து விவரம்', type: 'textarea', placeholder: 'e.g. Own house, 2 acres land (optional)' }
    ] },
    { id: 'contact', title: 'Contact', ta: 'தொடர்பு', help: 'Bureau mattum dhaan indha number-a paakum. Families-ku broker moolama dhaan share pannuvom.', fields: [
      { name: 'contact_name', label: 'Contact person · தொடர்பு கொள்பவர்', half: true },
      { name: 'contact_relation', label: 'Relation · உறவு', suggest: 'contact_relation', half: true },
      { name: 'phone', label: 'Mobile number · கைபேசி எண்', type: 'tel', required: true, half: true },
      { name: 'whatsapp', label: 'WhatsApp number', type: 'tel', half: true, help: 'Leave empty if same as mobile.' },
      { name: 'email', label: 'Email', type: 'email', half: true }
    ] },
    { id: 'expect', title: 'Expectations', ta: 'எதிர்பார்ப்பு', fields: [
      { name: 'pref_age_min', label: 'Partner age from · வயது முதல்', type: 'number', min: 18, max: 80, half: true },
      { name: 'pref_age_max', label: 'Partner age to · வயது வரை', type: 'number', min: 18, max: 80, half: true },
      { name: 'pref_castes', label: 'Preferred caste(s) · விரும்பும் சாதி', half: true, placeholder: 'Comma separated, or "Any"' },
      { name: 'pref_locations', label: 'Preferred location(s) · விரும்பும் இடம்', half: true, placeholder: 'e.g. Chennai, Coimbatore' },
      { name: 'expectations', label: 'Other expectations · மற்ற எதிர்பார்ப்பு', type: 'textarea' },
      { name: 'about', label: 'About the person · சுய விவரம்', type: 'textarea', placeholder: 'Nature, hobbies, habits…' }
    ] },
    { id: 'medical', title: 'Medical check', ta: 'மருத்துவ பரிசோதனை', help: 'Thirumanathukku munnaadi HIV, Hepatitis, Thalassemia maadhiri test edukkiradhu nalladhu. Reports bureau-kitta kudutha, matching families-ku results summary mattum kaatuvom; report files bureau-la mattum irukkum.', fields: [
      { name: 'medical_check_pref', label: 'Pre-marriage medical check · திருமணத்துக்கு முன் மருத்துவ பரிசோதனை', type: 'select', options: options(LABELS.medical_check_pref), blank: true, half: true },
      { name: 'blood_group', label: 'Blood group · இரத்த வகை', type: 'select', options: BLOOD_GROUPS.map(group => [group, group]), blank: true, half: true },
      { name: 'medical_tested_on', label: 'Tests done on', type: 'date', admin: true, half: true },
      { name: 'medical_lab', label: 'Lab / hospital', admin: true, half: true, max: 160 },
      ...MEDICAL_TESTS.map(([test, label, gender]) => ({ name: `mtest_${test}`, test, gender, label, type: 'select', options: options(LABELS.medical_result), blank: true, blankLabel: 'Not done', admin: true, half: true })),
      { name: 'medical_notes', label: 'Long-term illness / medication (bureau only, not shared)', type: 'textarea', admin: true }
    ] },
    { id: 'office', title: 'Office use', ta: 'அலுவலகம்', admin: true, fields: [
      { name: 'status', label: 'Status', type: 'select', options: options(LABELS.status), createOnly: true, half: true, value: 'active' },
      { name: 'registration_fee', label: 'Registration fee (₹)', type: 'number', min: 0, half: true },
      { name: 'fee_paid', label: 'Fee paid', type: 'checkbox', half: true },
      { name: 'admin_notes', label: 'Broker notes (private)', type: 'textarea' }
    ] }
  ];
  const NUMBER_FIELDS = new Set(['height_cm', 'monthly_income', 'pref_age_min', 'pref_age_max', 'registration_fee', 'birth_latitude', 'birth_longitude', 'rasi', 'nakshatra', 'pada', 'lagnam']);

  const escapeHtml = value => String(value ?? '').replace(/[&<>"']/g, char => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[char]);

  function control(field, value) {
    const id = `f-${field.name}`;
    const common = `id="${id}" name="${field.name}"${field.required ? ' required' : ''}`;
    const current = value ?? field.value ?? '';
    const select = (pairs, blank) => `<select ${common}>${blank ? `<option value="">${escapeHtml(field.blankLabel || '—')}</option>` : ''}${pairs.map(([key, label]) => `<option value="${escapeHtml(key)}"${String(current) === String(key) ? ' selected' : ''}>${escapeHtml(label)}</option>`).join('')}</select>`;
    switch (field.type) {
      case 'choice':
        return `<div class="mt-choice${field.images ? ' with-images' : ''}" role="radiogroup">${field.options.map(([key, label]) => {
          const [english, tamil] = label.split(' · ');
          const image = field.images?.[key] ? `<img src="${escapeHtml(field.images[key])}" alt="" width="120" height="120">` : '';
          return `<label><input type="radio" name="${field.name}" value="${key}"${String(current) === key ? ' checked' : ''}${field.required ? ' required' : ''}><span>${image}<strong>${escapeHtml(english)}</strong>${tamil ? `<em lang="ta">${escapeHtml(tamil)}</em>` : ''}</span></label>`;
        }).join('')}</div>`;
      case 'select': return select(field.options, field.blank);
      case 'rasi': return select(RASIS.en.map((_, index) => [index, rasiLabel(index)]), true);
      case 'star': return select(STARS.en.map((_, index) => [index, starLabel(index)]), true);
      case 'textarea': return `<textarea ${common} rows="2" maxlength="2000" placeholder="${escapeHtml(field.placeholder || '')}">${escapeHtml(current)}</textarea>`;
      case 'checkbox': return `<input type="checkbox" ${common}${current === true ? ' checked' : ''}>`;
      case 'place': return `<input ${common} list="mt-places" autocomplete="off" maxlength="${field.max || 160}" value="${escapeHtml(current)}">`;
      default: {
        const type = field.type || 'text';
        const attrs = [field.min !== undefined ? `min="${field.min}"` : '', field.max !== undefined && type === 'number' ? `max="${field.max}"` : '',
          field.max && type !== 'number' ? `maxlength="${field.max}"` : '', field.step ? `step="${field.step}"` : '',
          field.suggest ? `list="mt-${field.suggest}"` : '', field.placeholder ? `placeholder="${escapeHtml(field.placeholder)}"` : '',
          type === 'tel' ? 'inputmode="tel" autocomplete="tel"' : ''].filter(Boolean).join(' ');
        const shown = type === 'time' && current ? String(current).slice(0, 5) : current;
        return `<input type="${type}" ${common} ${attrs} value="${escapeHtml(shown)}">`;
      }
    }
  }

  function datalists() {
    const list = (id, values) => `<datalist id="${id}">${values.map(value => `<option value="${escapeHtml(value)}"></option>`).join('')}</datalist>`;
    return list('mt-places', PLACES.flatMap(place => [place[0], place[1]])) + Object.entries(SUGGEST).map(([key, values]) => list(`mt-${key}`, values)).join('');
  }

  // Renders the profile form into `form` and wires rasi→star filtering and birth-place lookup.
  // Entered value as-is; a calculated one as "may be / likely no — confirm with astrologer".
  function doshamText(value, source, short = false) {
    if (source === 'computed' && (value === 'yes' || value === 'no')) return LABELS[short ? 'calculatedShort' : 'calculated'][value];
    return LABELS.dosham[value] || '';
  }

  // `notes` adds a highlighted line under a field, e.g. what was calculated for it.
  function renderForm(form, { values = {}, admin = false, creating = true, sections = null, notes = {} } = {}) {
    const visible = SECTIONS.filter(section => (admin || !section.admin) && (!sections || sections.includes(section.id)));
    form.innerHTML = visible.map(section => `
      <fieldset class="mt-section" data-section="${section.id}">
        <legend>${escapeHtml(section.title)} <span lang="ta">· ${escapeHtml(section.ta)}</span></legend>
        ${section.help ? `<p class="mt-help">${escapeHtml(section.help)}</p>` : ''}
        <div class="mt-grid">${section.fields.filter(field => (admin || !field.admin) && (creating || !field.createOnly)).map(field => {
          const tag = field.type === 'choice' ? 'div' : 'label';
          return `
          <${tag} class="mt-field${field.half ? ' half' : ''}${field.third ? ' third' : ''}${field.type === 'checkbox' ? ' check' : ''}" ${tag === 'div' ? 'role="group"' : `for="f-${field.name}"`}${field.gender ? ` data-for-gender="${field.gender}"` : ''}>
            <span>${escapeHtml(field.label)}${field.required ? ' <b aria-hidden="true">*</b>' : ''}</span>
            ${control(field, field.test ? values.medical_results?.[field.test] : values[field.name])}
            ${field.help ? `<small>${escapeHtml(field.help)}</small>` : ''}
            ${notes[field.name] ? `<small class="warn">${escapeHtml(notes[field.name])}</small>` : ''}
          </${tag}>`;
        }).join('')}</div>
      </fieldset>`).join('') + datalists();
    const get = name => form.querySelector(`[name="${name}"]`);
    // Tests for one side only (semen analysis, AMH, PCOD) follow the chosen gender.
    const genderTests = () => {
      const gender = form.querySelector('[name="gender"]:checked')?.value;
      form.querySelectorAll('[data-for-gender]').forEach(wrapper => { wrapper.hidden = Boolean(gender) && wrapper.dataset.forGender !== gender; });
    };
    form.querySelectorAll('[name="gender"]').forEach(radio => radio.addEventListener('change', genderTests));
    genderTests();
    const rasi = get('rasi'), star = get('nakshatra');
    if (rasi && star) {
      // Rebuilt rather than hidden: iOS Safari ignores hidden <option>s.
      const filter = () => {
        const allowed = rasi.value === '' ? STARS.en.map((_, index) => index) : starsForRasi(Number(rasi.value));
        const keep = allowed.includes(Number(star.value)) && star.value !== '' ? star.value : '';
        star.innerHTML = `<option value="">—</option>${allowed.map(index => `<option value="${index}">${escapeHtml(starLabel(index))}</option>`).join('')}`;
        star.value = keep;
      };
      rasi.addEventListener('change', filter);
      star.addEventListener('change', () => {
        // Picking the star first: fill the rasi when the star sits in only one rasi.
        if (star.value === '' || rasi.value !== '') return;
        const homes = RASIS.en.map((_, index) => index).filter(index => starsForRasi(index).includes(Number(star.value)));
        if (homes.length === 1) { rasi.value = String(homes[0]); filter(); }
      });
      filter();
    }
    const place = get('birth_place');
    if (place) {
      const note = document.createElement('small');
      note.className = 'mt-place-note';
      place.after(note);
      const update = () => {
        const found = findPlace(place.value);
        if (get('birth_latitude') && found && place.dataset.lastMatch !== found[0]) {
          get('birth_latitude').value = found[2]; get('birth_longitude').value = found[3]; get('birth_timezone').value = found[4];
        }
        place.dataset.lastMatch = found ? found[0] : '';
        note.textContent = !place.value.trim() ? '' : found ? `✓ ${found[0]} · ${found[1]}` : admin ? 'Not in list — enter latitude/longitude below for an exact chart.' : 'Not in list — nearest district-a type pannunga (e.g. Salem).';
        note.classList.toggle('warn', Boolean(place.value.trim() && !found));
      };
      place.addEventListener('input', update);
      if (place.value) { place.dataset.lastMatch = findPlace(place.value)?.[0] || ''; update(); }
    }
    const height = get('height_cm');
    if (height) {
      const hint = height.parentElement.querySelector('small');
      const show = () => {
        const cm = Number(height.value);
        if (hint && cm >= 120) { const inches = Math.round(cm / 2.54); hint.textContent = `${cm} cm ≈ ${Math.floor(inches / 12)} ft ${inches % 12} in`; }
      };
      height.addEventListener('input', show); show();
    }
  }

  // Reads the form into the API payload: blanks become null, numbers become numbers.
  function readForm(form) {
    const data = {};
    for (const section of SECTIONS) for (const field of section.fields) {
      const element = form.elements.namedItem(field.name);
      if (!element) continue;
      if (field.type === 'checkbox') { data[field.name] = element.checked; continue; }
      const raw = (element.value ?? '').trim();
      if (field.test) {
        if (raw && (!field.gender || field.gender === data.gender)) (data.medical_results ||= {})[field.test] = raw;
        continue;
      }
      data[field.name] = raw === '' ? null : NUMBER_FIELDS.has(field.name) ? Number(raw) : raw;
    }
    if (data.birth_place && !form.elements.namedItem('birth_latitude')) {
      const found = findPlace(data.birth_place);
      Object.assign(data, found ? { birth_latitude: found[2], birth_longitude: found[3], birth_timezone: found[4] } : {});
    }
    for (const key of ['chevvai_dosham', 'rahu_ketu_dosham']) if (data[key] === null) data[key] = 'unknown';
    if (data.marital_status === null) data.marital_status = 'never_married';
    return data;
  }

  const loadImage = file => new Promise((resolve, reject) => {
    const url = URL.createObjectURL(file);
    const image = new Image();
    image.onload = () => { URL.revokeObjectURL(url); resolve(image); };
    image.onerror = () => { URL.revokeObjectURL(url); reject(new Error('This file is not a photo the browser can open. Please choose a JPG or PNG.')); };
    image.src = url;
  });
  function jpeg(image, longest, quality) {
    const scale = Math.min(1, longest / Math.max(image.naturalWidth, image.naturalHeight));
    const canvas = document.createElement('canvas');
    canvas.width = Math.round(image.naturalWidth * scale); canvas.height = Math.round(image.naturalHeight * scale);
    const context = canvas.getContext('2d');
    context.fillStyle = '#fff'; context.fillRect(0, 0, canvas.width, canvas.height);
    context.drawImage(image, 0, 0, canvas.width, canvas.height);
    return canvas.toDataURL('image/jpeg', quality);
  }
  // Base64 size is 4/3 of the bytes; the server accepts up to 500 KB photos and 40 KB thumbnails.
  const bytes = dataUrl => Math.ceil((dataUrl.length - dataUrl.indexOf(',') - 1) * 3 / 4);
  async function preparePhoto(file, kind = 'photo') {
    const image = await loadImage(file);
    let longest = kind === 'horoscope' ? 1800 : 1280, quality = 0.82, data = jpeg(image, longest, quality);
    while (bytes(data) > 480_000 && longest > 600) { quality = Math.max(0.6, quality - 0.08); longest = Math.round(longest * 0.85); data = jpeg(image, longest, quality); }
    let thumb = jpeg(image, 360, 0.72);
    if (bytes(thumb) > 38_000) thumb = jpeg(image, 260, 0.65);
    return { kind, data: data.split(',')[1], thumb: thumb.split(',')[1], preview: data };
  }

  window.Matrimony = { RASIS, STARS, PLACES, LABELS, SECTIONS, BLOOD_GROUPS, MEDICAL_TESTS, starsForRasi, rasiLabel, starLabel, findPlace, doshamText, medicalRows, renderForm, readForm, preparePhoto, escapeHtml };
})();
