// What makes a feature hard is rarely the feature. It's the situation around it: no signal, somebody already saw it, someone leaves in the middle.
// Each twist knows the words that give it away and the questions that situation always brings, whatever the feature is.
// q(id, question, why, ["Label|What gets written down|+part"], when)   The first choice is the smallest version.
const q = (id, ask, why, choices, when) => ({ id, ask, why, choices, when });
const MONEY = /\b(pay\w*|paid|money|rent|bills?|fees?|fare|₹|rs|rupees?|cost|price|refund|charge\w*|deposit|subscription|plan|membership|upi|wallet|expens\w+|dues|split\w*|ticket|salary|premium)\b/i;
const SHARED = /\b(us|we|our|shared?|together|group|team|both|everyone|roommates?|flatmates?|friends?|family|members?|class|collab\w*)\b/i;
const PLACE = /\b(location|gps|nearby|near|place|campus|class|gate|check.?in|attendance|there|map)\b/i;

const TWISTS = [
  { id: "offline", name: "works with no signal", weight: 4,
    words: /\boff ?line\b|\b(?:no|without|low|poor|bad|weak|zero) (?:any |the )?(?:signal|internet|network|net|wi-?fi|data|connection|range|connectivity)\b|\b(?:signal|internet|network|net|wi-?fi|connection) (?:goes|is|gets|cuts?|drops?|dies|went|not)\b|\bflight mode\b|\bairplane mode\b|\bsync(?:s|ed|ing)?\b.{0,20}\b(?:later|when|once|up|back|after|automatically)|\bback online\b|\bunderground\b/i,
    never: /\bonly look\b|\bneeds? (?:the )?(?:internet|signal)|\bonline only\b/i, cards: [
    q("delete", "What if one person deletes something while another is changing it?", "Both were offline, so neither could see what the other did.", ["The change wins, so it stays|If one deletes it and another changes it, it stays with the change.", "The delete wins|If one deletes it and another changes it, it's gone.", "The app asks|If one deletes it and another changes it, the app shows both and asks.|+history"], (x) => x.shared),
    q("again", "What if one ticks it off and another adds it again?", "Two phones did opposite things, and both were right at the time.", ["The later one counts|If one ticks it off and another adds it again, the later one counts.", "It's added again, with a note|It's added again, with a note about who ticked it off."], (x) => x.shared && /\b(check|tick|list|done|item|task|mark)/i.test(x.t)),
    q("clash", "When two changes clash, are people told?", "If it's settled in silence, someone thinks the app lost their work.", ["The last one stays, and they see what changed|The last change stays, and everyone can see what changed.|+history", "The app asks which to keep|When changes clash, the app asks which one to keep.|+history"], (x) => x.shared),
    q("days", "What if a phone stays offline for days?", "Its old changes arrive late and undo newer ones.", ["Older changes never replace newer ones|A change made earlier never replaces one made later.", "After 3 days, it asks first|A phone that was offline for more than 3 days asks before sending its changes."]),
    q("pending", "How do they know it hasn't been sent yet?", "They'll close the app thinking it's done.", ["A 'not sent yet' mark|Anything not sent yet has a small mark.", "A count at the top|The top of the screen says how many things are waiting to be sent."]),
    q("clock", "Whose time counts, the phone's or ours?", "Anyone can set their phone's clock back an hour.", ["The time it reached us|The time it reached us is what counts.", "The phone's time, checked|The phone's time counts, unless it's more than 5 minutes off."], (x) => !x.shared || /\b(attendance|time|deadline|submit|late)/i.test(x.t)),
    q("lost", "What if the phone dies before it's sent?", "It was only ever on that phone.", ["It's lost, and we say so|Until it's sent, it's only on that phone, and the app says so.", "Kept until it's sent|It's kept on the phone and sent the next time the app opens."]),
    q("cannot", "What can't be done offline?", "Paying, or taking the last seat, needs to be checked with everyone else.", ["Anything with money or a limit|Paying and anything limited waits for a signal.", "Everything works, and may be undone|Everything works offline, and is undone if it turns out not to be possible."], (x) => x.money || !x.shared),
  ] },
  { id: "seen", name: "others already saw it", weight: 4,
    words: /\b(?:already|even if|even after|after|once)\b.{0,28}\b(?:saw|seen|read|opened|watched|viewed|downloaded|forwarded|screenshot\w*|received)\b|\bunsend\b|\bun-send\b|\brecall\b|\bfor everyone\b|\bfrom (?:everyone|everybody|their|others?)(?:'?s)? (?:phones?|chats?|gallery|devices?|side)\b|\btake ?back\b.{0,20}\b(?:message|mail|email|photo|post|text)/i,
    never: /\buntil it's (?:read|seen|opened)|\bbefore (?:it's|they(?:'ve)?) (?:read|seen|open)/i, cards: [
    q("offline", "What about phones that were off or had no signal?", "It's still sitting on them.", ["It goes the next time they connect|On a phone that was offline, it goes the next time it connects.", "We say it may still be there|The sender is told it may still be on phones that are offline."]),
    q("replies", "What happens to replies, quotes and forwards of it?", "The original is gone, but its words are still quoted below.", ["Quotes say it was removed, forwards stay|Replies stay, quotes say it was removed, and forwarded copies stay.", "Quotes and forwards go too|Quotes and forwarded copies go too."]),
    q("trace", "What do the others see where it was?", "They saw it, so an empty space will make them ask.", ["A line saying it was removed|A line says it was removed, and by whom.", "Nothing at all|It disappears without a trace."]),
    q("alert", "Does the alert on their lock screen go away too?", "The first words are often in the alert.", ["The alert stays|The alert that already came stays.", "It goes too|The alert is taken off their lock screen too."]),
    q("until", "How long after can they still do this?", "A year later, it changes what a conversation was about.", ["One hour|They can do this for one hour.", "Two days|They can do this for two days.", "Any time|They can do this at any time."]),
    q("record", "Does anyone keep a record of what it said?", "If it was a threat, or the app is used at work, someone may need it later.", ["No, it's gone|Nobody keeps a copy, not even us.", "Admins can ask for it, for 30 days|A copy is kept for 30 days, and only an admin can ask for it.|+admin"]),
    q("saved", "What about screenshots and saved copies?", "You can't take those back, and people will think you can.", ["Say that copies stay|They're told that saved copies and screenshots stay.", "Remove what the app saved|Copies saved by the app are removed, and screenshots stay."]),
  ] },
  { id: "midway", name: "someone starts or stops in the middle", weight: 4,
    words: /\bmid[- ]?(?:month|way|week|sem\w*|term|year|cycle|season|game|trip|course|session)\b|\bhalf ?way\b|\bmiddle of\b|\bin between\b|\bin the middle\b|\bmov(?:es?|ed|ing) (?:out|in)\b|\bpro-?rat\w+|\b(?:only )?(?:for )?(?:the )?days? (?:used|stayed|present|they (?:used|stayed))\b|\b(?:joins?|joined|joining|leaves?|left|leaving) (?:\w+ )?(?:late|early|partway|midway)\b|\blate join\w*/i, cards: [
    q("part", "How is part of a {period} counted?", "12 days of a 31-day month isn't the same as 12 out of 30.", ["By the actual days|Part of a {period} is counted by the actual days.", "Always out of 30|Every month counts as 30 days.", "Only half or full|They pay for half or for all of it."], (x) => x.money),
    q("late", "What about a bill that comes after they've left?", "The electricity for their last weeks is billed a month later.", ["They still owe their days|They still owe their share for the days they were there.", "Settled with a guess on the last day|On their last day, it's settled with an estimate.", "Whoever stays pays it|Whoever stays pays it."], (x) => x.money && /\b(rent|bill|utilit|electric|flat|room|hostel|mess|expens|split)/i.test(x.t + x.app)),
    q("round", "Who pays the rupee that doesn't divide?", "₹1,000 between three people leaves ₹1 over, every single time.", ["Whoever paid the bill|Whoever paid the bill takes what's left over.", "A different person each time|What's left over goes to a different person each time."], (x) => x.money && /\b(split|share|divid|each|group|roommate|flatmate)/i.test(x.t + x.app)),
    q("who", "Who can say someone has left, and from which day?", "The day changes what everyone pays, so people will argue about it.", ["They say it, and one other confirms|The person says when they left, and one other person confirms it.", "Anyone, and it shows who|Anyone can mark it, and everyone sees who did.", "Only the one in charge|Only the person in charge can mark it.|+admin"], (x) => /\b(mov|leav|left|out|quit|exit)/i.test(x.t)),
    q("settled", "Do amounts that were already paid change?", "They paid on the 1st, and someone left on the 15th.", ["No, the difference goes on the next one|What's already paid stays, and the difference goes on the next one.", "Yes, and everyone sees why|It's worked out again, and everyone sees what changed.|+history"], (x) => x.money),
    q("deposit", "What about a deposit or an advance they gave?", "That's usually the largest amount, and the last thing anyone remembers.", ["Handled outside the app|Deposits are handled outside the app.", "Shown, and given back at the end|The deposit is shown, and given back after the last bill."], (x) => /\b(rent|flat|room|hostel|gym|pg|mess|lease)/i.test(x.t + x.app)),
    q("sofar", "What counts from the part they missed?", "Everyone else has a head start, or a week of work behind them.", ["They start from their own day|They're counted from the day they joined.", "They can catch up|They can still do what they missed, for one week."], (x) => !x.money),
    q("past", "Can someone who joins late see what came before?", "It was written when they weren't there.", ["No, only from the day they join|They see things from the day they joined.", "Yes, everything|They see everything from the start."], (x) => !x.money || SHARED.test(x.t)),
  ] },
  { id: "restart", name: "stops for a while, then starts again", weight: 4,
    words: /\bpaus\w+|\bfreez\w+|\bfroze\b|\bput .{0,12}on hold\b|\bstop .{0,20}\bfor (?:a|some|few|the|\d)|\btemporar\w+|\bresum(?:e|es|ing) (?:it|them|later|after|when)\b|\bfor a (?:bit|while)\b|\btak(?:e|ing) a break\b/i, not: /\b(?:song|music|video|movie|episode|quiz|timer)\b/i, cards: [
    q("bill", "When is the next bill after it starts again?", "They pause on the 10th and come back on the 20th. Is the bill date still the 1st?", ["It moves by the days they paused|The next bill date moves by the days they paused.", "The old date stays, and they pay less|The bill date stays the same, and that month costs less."], (x) => x.paid),
    q("fails", "What if the payment fails when it starts again?", "Their card may have expired while it was paused.", ["It stays paused, and they're told|If the payment fails, it stays paused and they're told.|+alerts", "It works for 3 days while they fix it|It works for 3 days while they fix the payment.|+alerts"], (x) => x.paid),
    q("works", "What still works while it's paused?", "If everything opens, nobody pays. If nothing opens, they can't get their own things out.", ["They can look, but not add anything|While it's paused, they can look at everything but not add or change anything.", "Nothing opens, nothing is deleted|While it's paused, nothing opens and nothing is deleted."], (x) => x.paid),
    q("long", "How long can a pause last, and how often?", "Without a limit, people pay one month and pause eleven.", ["One month, once a year|A pause lasts one month at most, once a year.", "Three months in total a year|They can pause for three months in total every year."]),
    q("start", "How does it start again?", "They'll have forgotten about it when the money goes.", ["By itself, and they're told 3 days before|It starts again by itself, and they're told 3 days before.|+alerts", "Only when they say so|It starts again only when they say so."]),
    q("price", "Do they get the old price when they come back?", "The price may have gone up while they were away.", ["Yes, the price they left with|They come back to the price they left with.", "No, today's price|They pay today's price, and see it before they start again."], (x) => x.paid),
    q("team", "Does the whole team pause, or one person?", "One seat paused for a month is a discount in disguise.", ["The whole team|Only the whole team can pause.", "Single seats|Single seats can be paused."], (x) => x.kind === "team"),
    q("packed", "What about something that's already packed or on its way?", "It was paid for before they pressed pause.", ["It still comes|Anything already packed still comes.", "It's stopped if it hasn't left|It's stopped if it hasn't left yet."], (x) => x.kind === "delivery"),
    q("others", "What happens to people who depend on it?", "Someone else may be waiting on them, or using the same thing.", ["They're told|People who depend on it are told.|+alerts", "Nothing changes for them|Nothing changes for them until it starts again."], (x) => !x.paid),
  ] },
  { id: "sos", name: "someone needs help quickly", weight: 4,
    words: /\bemergenc\w+|\bsos\b|\bpanic\b|\bdanger\w*|\bambulance\b|\baccident\b|\bblood\b|\bhelp button\b|\bunsafe\b|\bin trouble\b|\bfeels? (?:un)?safe\b/i, cards: [
    q("nobody", "What if nobody answers?", "The first person is asleep, and their phone is on silent.", ["The next person after one minute|If nobody answers in one minute, the next person is told.|+alerts", "Everyone at once|Everyone on the list is told at once.|+alerts"]),
    q("mistake", "How do they call it off if it was a mistake?", "It'll be pressed in a pocket. But an attacker could cancel it too.", ["5 seconds to cancel|They have 5 seconds to cancel before anyone is told.", "Cancelling needs a PIN|Cancelling needs a PIN, and the others see that it was cancelled."]),
    q("signal", "What if there's no signal, or 2% battery?", "That's when it's needed most.", ["It sends an SMS instead|With no internet, it sends an SMS.", "It keeps trying, and says so|It keeps trying, and shows that it hasn't gone through."]),
    q("who", "Who is told first?", "A friend may be far away, and a guard may be 2 minutes away.", ["People they chose|People they chose before are told.", "Whoever is closest|Whoever is closest is told first.|+place"]),
    q("shows", "What do helpers see, and for how long?", "They need the place now, and shouldn't have it tomorrow.", ["The place, until it's over|Helpers see the live place until it's marked as over.|+place", "The place and a number, for an hour|Helpers see the place and a phone number for an hour.|+place"]),
    q("false", "What about people who press it for fun?", "After three false alarms, nobody runs any more.", ["We talk to them|Someone from our team talks to them.|+admin", "Two warnings, then it's off|After two false alarms, it's turned off for them.|+admin"]),
    q("promise", "What do we tell them it can't do?", "People will trust it with their life.", ["It doesn't replace calling 112|The screen says it doesn't replace calling 112."]),
  ] },
  { id: "held", name: "money waits until something happens", weight: 4,
    words: /\bescrow\b|\bhold(?:s|ing)? (?:the |my |their )?(?:money|payment|amount)\b|\brelease\w* (?:the )?(?:money|payment)\b|\b(?:pay|paid|payment|money)\b.{0,24}\b(?:only (?:after|when|once|if)|after (?:i|they|the|it|work|delivery|getting)|once (?:i|they|the|it))\b|\bsecurity (?:money|deposit)\b|\bdeposits?\b|\badvance (?:payment|money|pay)\b|\bpay later\b|\bmilestones?\b|\bstak(?:e|ing) money\b|\bbets?\b|\bchip(?:ping|s)? in\b|\bcrowd ?fund\w*/i, cards: [
    q("where", "Where is the money while it waits?", "Holding other people's money has legal rules, even for a student app.", ["Nobody holds it, they pay at the end|Nobody holds it. They pay when it's done.", "A payment company holds it|A payment company holds it until it's done.|+money"]),
    q("done", "Who says it's done?", "The one who gets the money says yes, and the one who pays isn't sure.", ["The one who pays|The person who paid says it's done.", "Both say yes|Both say it's done."]),
    q("argue", "What if one says it's done and the other says it isn't?", "This will happen, and both will write to you.", ["We look at it and decide|Our team looks at it and decides within 3 days.|+admin", "It's split in half|If they can't agree, it's split in half."]),
    q("silent", "What if nobody says anything?", "The money can't wait forever.", ["It goes through after 3 days|If nobody says anything for 3 days, it goes through.", "It goes back after 7 days|If nobody says anything for 7 days, it goes back."]),
    q("halfway", "What if it's called off halfway?", "Some of the work or time is already spent.", ["All of it goes back|If it's called off, all of it goes back.", "They get paid for what was done|What's done is paid, and the rest goes back."]),
    q("short", "What if it costs more or less than what was put in?", "The amount was a guess at the start.", ["The difference is settled at the end|The difference is settled at the end.", "Never more than what was put in|It never costs more than what was put in."]),
  ] },
  { id: "quiet", name: "the other person shouldn't know", weight: 3.6,
    words: /\bwithout (?:them|him|her|anyone|any ?one|others?|people|the (?:other|sender|person|group|admin|owner|seller)|my \w+|their \w+|telling|notify\w+|letting|making)\b.{0,24}|\bsilent(?:ly)?\b|\bquietly\b|\bsecretly\b|\bdon'?t (?:want|let|tell|notify).{0,16}(?:know|see|find out|them|him|her)\b|\b(?:no ?one|nobody|they|he|she) (?:should(?:n'?t)?|won'?t|doesn'?t|don'?t|can'?t|will not) (?:know|see|find out|notice|get to know)\b|\bhid(?:e|ing|den)\b.{0,24}\bfrom\b|\bstealth\b|\bghost mode\b|\bsneak\w*|\bshadow ?ban\w*/i, cards: [
    q("other", "What does the other person see?", "If something looks different, they'll work it out.", ["Everything looks the same to them|To the other person, everything looks the same.", "It looks normal, but it's never a lie|It looks normal, but if they ask, the app doesn't lie."]),
    q("clue", "What could give it away?", "A tick that never turns blue, a name missing from a list, a photo that vanished.", ["We go through every place it shows|Every place where it would show is checked first.", "Some things may give it away, and we say so|They're told what might still give it away."]),
    q("both", "What about places where both of them are?", "They're in the same group, class or order.", ["It only works between the two of them|In shared places, everything shows as usual.", "It works there too|It works in shared places too."]),
    q("urgent", "Could it hide something urgent?", "The one message that mattered came on the one night it was on.", ["Calls and mentions still come through|Calls and mentions still come through.", "No, it's hidden, and there's a list|It's all hidden, and there's a list to look at later."]),
    q("after", "What shows up when it's turned off?", "Either everything arrives at once, or it's gone for good.", ["What was missed, without alerts|What they missed is there, without alerts.", "Nothing from that time|Nothing from that time shows up."]),
    q("harm", "Could someone use it to hide something harmful?", "Hiding things is useful for safety and also for hurting someone.", ["Reports still work|Anything reported can still be seen by our team.|+report", "It can't be used by admins or sellers|People with power over others can't use it."]),
  ] },
  { id: "anon", name: "nobody knows who it was", weight: 3.8,
    words: /\banonym\w+|\bwithout (?:us|you|admins?|them|anyone) knowing who\b|\bwithout (?:my |their |his |her |showing |giving |a )*(?:real )?(?:names?|identity)\b|\bno names?\b|\bhid(?:e|den|ing) (?:my |their )?(?:name|identity)\b|\bincognito\b|\bsecret (?:santa|admirer|crush)\b|\bnobody knows who\b|\bno one knows who\b/i, cards: [
    q("really", "Does anyone know who it really was?", "\"Anonymous\" can mean hidden from people, or hidden from you too.", ["Nobody, not even us|Nobody can find out who it was, not even us.", "We can, only for a serious threat|Our team can find out, only when there's a serious threat.|+admin"]),
    q("guess", "What if the details give them away?", "Only two people in that class have that problem.", ["A warning before they send it|Before sending, they're reminded that details can give them away.", "Shown only when there are 5 or more|Nothing is shown until there are at least 5."]),
    q("hurt", "What if it's used to hurt someone?", "It names a real person, and nobody can be held to it.", ["Hidden as soon as it's reported|A post is hidden as soon as someone reports it.|+report", "Someone reads it before it shows|Someone reads each one before it shows.|+approve"]),
    q("reply", "How can they be answered without being found out?", "The person may need help, or more details may be needed.", ["Replies go to the post|Replies are written under it, where they can read them.", "A private chat without names|They can chat without names.|+chat"]),
    q("many", "What stops one person doing it ten times?", "Ten angry posts can come from one person.", ["One a day from each account|Each account can do it once a day.", "Nothing for now|There's no limit yet."]),
    q("block", "How do you block someone who has no name?", "They'll be back with the next post.", ["The account is blocked without showing who it is|The account is blocked, and nobody is told whose it is.|+admin", "Posts can be removed, people can't|Posts are removed, but nobody is blocked."]),
  ] },
  { id: "mutual", name: "both sides have to do their part", weight: 3.8,
    words: /\bboth\b.{0,24}\b(?:agree|confirm|accept|rate|rated|say|have to|need to|must|should|do|press|pay|approve|like|swipe|scan|finish|sign)\w*\b|\bmutual\w*|\beach other\b|\buntil? both\b|\bonly (?:if|when) (?:the )?other\b|\bboth (?:sides|parties|people|of (?:us|them|you))\b|\bif (?:he|she|they) also\b|\bboth (?:drivers?|riders?|buyers?|sellers?|students?|friends?)\b/i, cards: [
    q("one", "What if only one of them does it?", "One is waiting, and the other forgot about it.", ["It's cancelled after a day|If the other doesn't do it within a day, it's cancelled.", "It counts for the one who did|After a day, it counts for the one who did it."]),
    q("knows", "Does the first one know the other hasn't?", "\"Still waiting\" tells them something about the other person.", ["Yes, and they can remind them once|They see that the other hasn't yet, and can remind them once.|+alerts", "No, only when both are done|Nothing shows until both are done."]),
    q("differ", "What if they say different things?", "One says it happened, and the other says it didn't.", ["It doesn't count until they match|It doesn't count until both say the same.", "We look at it|Our team looks at it.|+admin"]),
    q("back", "Can one of them change their mind after?", "The other has already counted on it.", ["No, once both agreed it's fixed|Once both agreed, it can't be changed by one of them.", "Yes, and the other is told|Either can change their mind, and the other is told.|+alerts"]),
    q("gone", "What if one of them isn't there any more?", "They deleted the app, or blocked the other.", ["It ends for both|If one is gone, it ends for both.", "The other can finish it alone|The other can finish it alone."]),
  ] },
  { id: "behalf", name: "someone does it for another person", weight: 3.6,
    words: /\b(?:for|on behalf of) (?:my |his |her |their |a |your |our )?(?:mom|mum|mother|dad|father|parents?|grand\w+|nani|nana|dadi|dada|kids?|child\w*|son|daughter|friends?|someone else|elder\w*|old people|roommates?|sick|other people|others|another person|family)\b|\bprox(?:y|ies)\b|\bfor someone (?:else|who|without)\b|\bfamily (?:account|member)\b|\bwithout (?:a )?(?:smart ?)?phones?\b|\bshar(?:e|ed|ing) (?:an? |my |the |one )?(?:account|login|password)\b|\bon (?:his|her|their|my) behalf\b/i, cards: [
    q("agree", "How do we know the other person agreed?", "Someone can sign up an ex, or a parent who has no idea.", ["They get a code and read it out|The other person gets a code by SMS and reads it out.|+code", "We take their word for it|The person who does it says they have permission."]),
    q("name", "Whose name does it show?", "The other side needs to know who is really coming, paying or asking.", ["The person it's for|It shows the person it's for.", "Both names|It shows who it's for and who did it."]),
    q("told", "Which of them gets the messages?", "One can act on them, and the other is the one it's about.", ["The one who did it|Messages go to the person who did it.", "Both|Both get the messages.|+alerts"]),
    q("cannot", "What can't be done for someone else?", "Reading their messages or moving their money is different from ordering their lunch.", ["Anything with money or private details|Money and private details can't be handled for someone else.", "Nothing is off limits|Everything can be done for them."]),
    q("wrong", "Who's responsible when it goes wrong?", "The wrong size, the wrong date, or a bill nobody wants.", ["The one who did it|The person who did it is responsible.", "The one it was for|The person it was for is responsible."]),
    q("end", "How does the other person end it?", "They may not even have the app.", ["They reply STOP to the SMS|They can end it by replying STOP to an SMS.", "They ask us|They can ask us to end it.|+admin"]),
  ] },
  { id: "child", name: "a child or a parent is involved", weight: 3.6,
    words: /\bkids?\b|\bchild(?:ren)?(?:'?s)?\b|\bminors?\b|\bunder ?1\d\b|\bparental\b|\bparents?\b|\bteens?\b|\bson\b|\bdaughter\b|\bguardians?\b/i, cards: [
    q("real", "How do we know it's really the parent?", "A friend's number saved as \"Papa\" works just as well.", ["A code sent to a number the college or school has|A code goes to the number that's on record.|+code", "The number they give us|We use the number they give us."]),
    q("sees", "What does the parent see, and does the child know?", "If they find out later, they'll stop using it.", ["Only this, and both know|The parent sees only this, and both of them know it.", "Everything|The parent sees everything the child does here."]),
    q("noanswer", "What if the parent doesn't answer?", "They're at work, and the child is waiting.", ["It waits, and the child is told|It waits, and the child sees that it's waiting.", "It goes ahead after an hour|It goes ahead after an hour.", "It's a no after a day|No answer in a day means no."], (x) => /approv|permission|allow|ok|yes|accept/i.test(x.t)),
    q("urgent", "What if the child needs it right now?", "A bus home at night can't wait for a yes.", ["Small things go through, and the parent is told|In an emergency it goes through, and the parent is told.|+alerts", "They call the parent|They have to call the parent."]),
    q("two", "What if two parents want different things?", "One says yes and the other says no.", ["Only one parent is in charge|One parent is in charge, chosen at the start.", "A no wins|If one says no, it's a no."]),
    q("grown", "When does it stop?", "They turn 18 and still need permission.", ["At 18, by itself|It ends by itself when they turn 18.", "When the parent ends it|It ends when the parent turns it off."]),
  ] },
  { id: "newphone", name: "a new phone, number or lost access", weight: 3.8,
    words: /\b(?:new|chang\w+|lost|lose|stolen|broke\w*|switch\w*|another) (?:my |the |their |a |to a )?(?:new )?(?:phone|number(?! of)|sim|device|mobile)\b|\bphone (?:is |gets |got |was )?(?:lost|stolen|broken?|dead|dies)\b|\bback ?up\b|\bforg[oe]t\w* (?:my |the |their )?(?:password|pin|login)\b|\block(?:ed)? out\b|\bno longer have\b/i, cards: [
    q("prove", "How do they prove it's them without the old phone?", "A thief would say exactly the same thing.", ["A code to their email|A code goes to their email.|+code", "Someone they chose confirms it|A person they chose earlier confirms it's them.|+approve"]),
    q("old", "What happens on the old phone?", "It's still signed in, and someone else may be holding it.", ["It's signed out straight away|The old phone is signed out straight away.", "It's signed out, and its copy is deleted|The old phone is signed out and its copy is deleted."]),
    q("someone", "What if the old number belongs to someone else now?", "Numbers are given to new people after a few months.", ["The new owner sees nothing old|Someone who gets the number starts with nothing.", "We ask again every 6 months|Every 6 months, we check that the number is still theirs.|+alerts"]),
    q("comes", "What comes along, and what doesn't?", "They'll assume everything does.", ["A list before they start|Before they start, they see what comes along and what doesn't.", "Everything|Everything comes along."]),
    q("half", "What if it stops halfway?", "Half is on the new phone, and the old one is wiped.", ["The old one stays until it's done|The old copy stays until everything has arrived.", "It carries on from there|It carries on from where it stopped."]),
    q("both", "Can both phones be used for a while?", "Something new may happen on each of them.", ["No, one at a time|Only one phone works at a time.", "Yes, for a week|Both work for one week."]),
  ] },
  { id: "turns", name: "people take turns", weight: 3.6,
    words: /\b(?:take|taking|whose|my|your|by|in|next|their) turns?\b|\bturns\b|\brotat\w+|\bduty\b|\bduties\b|\bchores?\b|\brosters?\b|\bround.?robin\b|\bshifts\b|\balternat(?:e|ing|ely)\b/i, not: /\btokens?\b|\bqueue|\bdoctor|\bclinic/i, cards: [
    q("away", "What if it's their turn and they're away?", "Home for the weekend, or sick.", ["The next person, and they do two later|The next person does it, and they take that person's turn later.", "They find someone to swap|They have to find someone to swap with.|+request"]),
    q("skipped", "What if they just don't do it?", "The others notice, and nobody wants to say it.", ["It stays theirs until it's done|It stays their turn until it's done.", "It moves on, and it shows|It moves to the next person, and everyone sees it was skipped."]),
    q("says", "Who says it was done?", "They'll say yes. The sink will say no.", ["They tick it themselves|The person ticks it themselves.", "Someone else confirms it|Someone else confirms it.|+approve"]),
    q("new", "Where does someone new go in the order?", "First looks unfair, and last means a free month.", ["At the end|Someone new goes to the end.", "They pick a place|Someone new picks a place in the order."]),
    q("equal", "Do all turns count the same?", "Bathroom cleaning isn't the same as taking out the bin.", ["Yes|Every turn counts the same.", "Harder ones count double|Harder ones count as two turns."]),
    q("start", "Who starts, and who can change the order?", "Whoever sets it up can put themselves last.", ["Picked at random|The first order is picked at random.", "The group agrees|A change needs everyone to agree.|+approve"]),
  ] },
  { id: "vote", name: "a group decides", weight: 3.5,
    words: /\bvot\w+|\bpolls?\b|\bmajority\b|\bmost (?:people|votes|of (?:them|us))\b|\bgroup decides?\b|\beveryone (?:has to |must |needs to |should )?agrees?\b|\bunanimous\w*|\bconsensus\b|\bdecide together\b/i, cards: [
    q("tie", "What if it's a tie?", "With four people, it often is.", ["The person who started it decides|If it's a tie, the person who started it decides.", "A second round with the top two|If it's a tie, there's a second round with the top two."]),
    q("enough", "How many have to vote before it counts?", "Two of thirty people voted. Is that the group's decision?", ["Whoever votes, counts|It counts however many vote.", "At least half|It counts only if at least half of them vote."]),
    q("ends", "When does it close?", "The last vote comes after the tickets are booked.", ["At a time they pick|It closes at a time picked at the start.", "When everyone has voted|It closes when everyone has voted, or after a day."]),
    q("change", "Can they change their vote?", "They'll see the others' votes and change their mind.", ["Yes, until it closes|They can change their vote until it closes.", "No|A vote can't be changed."]),
    q("see", "Can people see who voted for what while it's open?", "People follow the first votes, or are afraid to disagree.", ["Only the result, at the end|They see the result only when it closes.", "The numbers, without names|They see the numbers, but not the names."]),
    q("after", "What if the winner turns out not to be possible?", "It's sold out, or the price has doubled.", ["Second place wins|If it's not possible, second place wins.", "They vote again|If it's not possible, they vote again."]),
    q("who", "Who gets a vote?", "Someone joined five minutes ago, and someone else isn't even coming.", ["Everyone in the group when it starts|Everyone who's in the group when it starts can vote.", "Only the people it affects|Only people who are part of it can vote."]),
  ] },
  { id: "queue", name: "people wait in a line", weight: 3.6,
    words: /\bqueues?\b|\b(?:ahead of|before) me\b|\btokens?\b|\bin line\b|\bline number\b|\bwait(?:ing)? (?:time|number|in|line)\b|\bnow serving\b|\bskip the line\b|\bvirtual line\b|\bstand(?:ing)? in\b/i, cards: [
    q("absent", "What if their number comes and they aren't there?", "They went for tea because the app said 20 minutes.", ["They go back three places|If they aren't there, they go back three places.", "They lose their place after 5 minutes|After 5 minutes, they lose their place."]),
    q("wrong", "What if the waiting time is wrong?", "One person takes 40 minutes, and everyone's time is off.", ["Show how many are ahead, not minutes|It shows how many are ahead, not minutes.", "Minutes, updated each time|It shows minutes, worked out again after each person."]),
    q("walkin", "What about people who walk in without the app?", "They've been standing there since 8.", ["They get a number at the counter|Someone at the counter gives them a number in the same line.|+update", "Two lines|People with the app and people without it have separate lines."]),
    q("ahead", "Who can go ahead of the others?", "An emergency, an old person, or a friend of the person at the counter.", ["Nobody|Nobody can go ahead.", "The counter decides, and it shows why|The person at the counter can let someone ahead, and it shows why.|+admin"]),
    q("next", "Who presses \"next\"?", "If they forget, the whole line stands still.", ["The person at the counter|The person at the counter presses \"next\".|+update", "Each person, when they're done|Each person marks it when they're done."]),
    q("hold", "What stops people taking a number just in case?", "Half the line isn't coming.", ["One number per person|Each person can hold one number.", "It has to be confirmed when they're near|They confirm when five people are ahead of them.|+alerts"]),
    q("tell", "When are they told to come?", "Too early and they wait, too late and they miss it.", ["When three are ahead|They're told when three people are ahead of them.|+alerts", "They choose|They choose how early they want to know.|+reminder"]),
  ] },
  { id: "reply", name: "someone has to answer in time", weight: 3.4,
    words: /\b(?:no|without) (?:reply|response|answer)\b|\b(?:doesn'?t|don'?t|does not|didn'?t|not) (?:reply|respond|accept|answer|confirm|pick up|show up)\w*\b|\bauto(?:matically)?.{0,4}(?:accept|approve|reject|assign|cancel|decline)\w*\b|\b(?:reply|respond|accept|answer|confirm)\w* (?:with)?in\b|\bnext person\b|\bgoes to (?:the )?next\b|\bmin(?:ute)?s? to (?:say|reply|accept|respond|confirm)\b/i, cards: [
    q("none", "What happens if nobody answers at all?", "The last person on the list says nothing too.", ["It ends, and the person who asked is told|If nobody answers, it ends and the person who asked is told.|+alerts", "It starts again from the top|If nobody answers, it starts again from the top once."]),
    q("just", "What if they answer just after the time is up?", "They pressed yes, and it was already given to someone else.", ["Too late, and they see why|If they're too late, they see why.", "It still counts if nobody else has it|A late yes still counts if nobody else took it."]),
    q("night", "Does the time run at night and on holidays?", "Ten minutes at 3 am isn't ten minutes.", ["Yes, always|The time always runs.", "Not from 10 pm to 8 am|The time stops from 10 pm to 8 am."]),
    q("order", "Who is asked next, and in what order?", "The same person will always be first, or always last.", ["In the order they joined|They're asked in the order they joined.", "Whoever is most likely to be free|Whoever is free or closest is asked first."], (x) => /next|assign|someone|else/i.test(x.t)),
    q("often", "What if someone never answers?", "Everyone after them waits each time.", ["They're skipped after three times|After three times without an answer, they're skipped.", "Nothing for now|Nothing happens for now."]),
  ] },
  { id: "approval", name: "someone has to say yes first", weight: 2.9,
    words: /\bapprov\w+|\bpermission\b|\bconsent\b|\b(?:admin|warden|owner|teacher|manager|hod|parents?|moderator|seller|host|landlord|boss|faculty|prof\w*|coordinator) (?:has to |must |needs to |should |will |can |first )?(?:say|accept|allow|confirm|check|verif|sign|ok)\w*\b|\bsign(?:ed)? ?off\b|\bneeds? (?:an? )?(?:ok|yes|go.?ahead)\b/i, cards: [
    q("silent", "What if they never answer?", "It says \"pending\", and the day it was for goes by.", ["It's a no after a day, and they're told|No answer in a day means no, and the person is told.|+alerts", "It goes to someone else after a day|After a day, it goes to someone else.|+alerts"]),
    q("away", "Who says yes when they're away?", "On leave, asleep, or just not looking.", ["Nobody, it waits|It waits until they're back.", "A second person they name|They name a second person who can say yes.|+admin"]),
    q("edit", "What if it's changed after the yes?", "Approved for one day, then edited to five.", ["It needs a new yes|Any change needs a new yes.", "Small changes don't|Small changes don't need a new yes, but they're shown."]),
    q("back", "Can a yes be taken back?", "Something came up, and the person has already left.", ["No|A yes can't be taken back.", "Yes, until it starts, with a reason|A yes can be taken back until it starts, with a reason."]),
    q("why", "Do they have to say why it's a no?", "Without a reason, the same request comes back an hour later.", ["Yes, from a short list|A no comes with a reason from a short list.", "Only if they want|They can add a reason if they want."]),
    q("two", "What if one says yes and the other says no?", "Now it's between two people, and the app is in the middle.", ["A no wins|If one says no, it's a no.", "The last one decides|The last one in the chain decides."], (x) => /\b(then|both|and|two|first)\b/i.test(x.t)),
  ] },
  { id: "guess", name: "the app works it out by itself", weight: 3,
    words: /\bauto[- ]?(?:detect|tag|categor|sort|recogni|suggest|fill|correct|translat|mark|identif)\w*|\bdetect\w*|\brecogni[sz]\w+|\bautomatically (?:know|find|detect|tag|sort|mark|identify|tell|figure|categor|understand|add|log|count)\w*|\bsuggest\w*|\bpredict\w*|\brecommend\w*|\bsmart(?:ly)?\b|\bai\b|\bguess\w*|\btranslat\w+|\bidentif\w+|\bbased on\b|\bfrom (?:a |the |my )?(?:photo|picture|pic|voice|bill photo|receipt|screenshot)\b|\bby (?:voice|listening|scanning)\b|\blistens?\b|\btells? (?:me )?(?:if|when|whether)\b|\bknows? (?:when|if|that)\b|\bfigur\w+ out\b|\bfair (?:price|share)\b/i, cards: [
    q("wrong", "What happens when it gets it wrong?", "It will, and one bad miss is what people remember.", ["They fix it with one tap|They can fix it with one tap.", "They fix it, and it remembers|They can fix it, and it remembers for next time.|+history"]),
    q("unsure", "What does it do when it isn't sure?", "A confident wrong answer is worse than \"I don't know\".", ["It says so and asks|When it isn't sure, it says so and asks.", "It does nothing|When it isn't sure, it does nothing."]),
    q("act", "Does it act by itself, or ask first?", "Showing a guess is harmless. Sending, paying or deleting because of one isn't.", ["It asks first|It shows what it thinks and asks first.", "It acts, and they can undo it|It acts by itself, and they can undo it.|+bin"]),
    q("worse", "Which mistake is worse, a miss or a false alarm?", "You can lower one, but the other goes up.", ["A miss is worse|It speaks up too often rather than miss one.", "A false alarm is worse|It stays quiet unless it's quite sure."], (x) => /detect|tell|alert|warn|know|listen|flag|spot/i.test(x.t)),
    q("first", "What does it do on the first day?", "It knows nothing about them yet.", ["It asks three questions|At the start, it asks three questions.", "It shows what's usual for everyone|At first, it shows what's usual for everyone."], (x) => /suggest|recommend|predict|based on|smart|ai\b|learn/i.test(x.t)),
    q("data", "What does it need to know about them?", "The better it guesses, the more it has to watch.", ["Only what they do here|It uses only what they do in this app.", "They choose what it can use|They choose what it can use.|+hide"]),
    q("why", "Do they see why it said that?", "\"Because the app says so\" doesn't convince anyone.", ["One line with the reason|It shows the reason in one line.", "No|It doesn't show a reason."]),
  ] },
  { id: "proof", name: "we have to trust what they say", weight: 2.9,
    words: /\bproofs?\b|\bprov(?:e|es|ing)\b|\bverif\w+|\bcheck(?:s|ed|ing)?[- ]?in\b|\bgps\b|\bprox(?:y|ies)\b|\bselfies?\b|\breally (?:there|did|went|is|was|has|have|came)\b|\bfakes?\b|\bfak(?:e|ing)\b|\bgenuine\b|\bupload (?:a |the |their |my )?(?:photo|pic|bill|screenshot|id|receipt)\b|\bqr\b|\bscan\w*|\bstudent id\b|\bid card\b|\bactually\b|\bwithin \d+ ?(?:m|km|meters?|metres?)\b/i, cards: [
    q("borrow", "What stops someone using an old photo, code or a friend's phone?", "It takes them about a day to find out how.", ["It has to be done there and then|It only works live, at that moment.", "The code changes every few seconds|The code changes every few seconds.|+code", "Nothing for now|We trust people for now."]),
    q("honest", "What if it says no to someone honest?", "Their camera is broken, or the building blocks GPS.", ["Someone can approve it by hand|Someone can approve it by hand.|+admin", "They can try another way|They can prove it another way."]),
    q("near", "How close counts as being there?", "Phones can be 50 metres off, and two rooms can be 5 metres apart.", ["Within 100 metres|Being within 100 metres counts.|+place", "A code that's only visible there|A code that's only visible there has to be scanned.|+code"], (x) => PLACE.test(x.t)),
    q("checks", "Who checks it, and how fast?", "If nobody does, it's only for show.", ["Nobody, only when someone complains|It's checked only when someone complains.", "One person, within a day|One person checks it within a day.|+admin"]),
    q("keep", "How long do we keep the photo or ID?", "A folder of ID cards is the worst thing to lose.", ["Deleted once it's checked|It's deleted as soon as it's checked.", "30 days|It's kept for 30 days, then deleted."], (x) => /photo|pic|id\b|selfie|bill|screenshot|scan|face|aadhaar/i.test(x.t)),
    q("caught", "What happens to someone who's caught?", "Doing nothing tells everyone else it's fine.", ["It doesn't count, and they're told|It doesn't count, and they're told why.", "They can't use it for a month|They can't use it for a month.|+admin"]),
  ] },
  { id: "scarce", name: "there aren't enough for everyone", weight: 3.1,
    words: /\blast (?:one|seat|slot|piece|ticket|spot|item|copy|room|bed)\b|\blimited\b|\bfirst come\b|\bfcfs\b|\bonly \d+ (?:seats?|slots?|spots?|pieces?|people|left|copies|tickets?|persons?|players?)\b|\bwait ?list\w*|\btatkal\b|\bflash sale\b|\bsold out\b|\bwho ?ever\b.{0,24}\bfirst\b|\bhold(?:s|ing)? .{0,16}(?:seat|slot|spot|item|table|room)s?\b|\bclaim\w*|\bgrab\w*|\breserv\w+|\bfree slots?\b|\bavailab\w+|\bbook(?:s|ing|ed)?\b/i, cards: [
    q("same", "Two people take the last one in the same second. Who gets it?", "Both screens said it was free.", ["Whoever reached us first|Whoever reached us first gets it, and the other is told straight away.", "Whoever pays first|Whoever pays first gets it."]),
    q("hold", "How long is it kept for them while they decide or pay?", "They opened it, and then their mom called.", ["5 minutes, with a countdown|It's kept for 5 minutes, with a countdown.", "Not at all|It isn't kept until they finish."]),
    q("noshow", "What if they take it and don't use it?", "It sits empty, and someone else wanted it.", ["It's free again after 15 minutes|If they don't come within 15 minutes, it's free again.", "Three times, then a week's break|After three times, they can't book for a week.|+admin"]),
    q("many", "How many can one person take?", "One person with five friends' accounts takes them all.", ["One|Each person can take one.", "Two a week|Each person can take two a week."]),
    q("next", "When one comes free, who gets it?", "Whoever happens to look, or whoever waited longest?", ["Whoever looks first|Whoever sees it first can take it.", "The first person waiting, for 15 minutes|The first person waiting is offered it for 15 minutes.|+waitlist +alerts"]),
    q("fair", "Is it fair to someone with slow internet?", "The same people always win when it's about speed.", ["Fastest wins, and we say so|The fastest wins, and it says so.", "Picked at random after an hour|Everyone who asks within an hour has the same chance."], (x) => /first|opens?|sale|tatkal|limited|rush/i.test(x.t)),
  ] },
  { id: "together", name: "several people change the same thing", weight: 2.8,
    words: /\bshared\b|\btogether\b|\bboth (?:of us|can|add|edit|see|tick)\b|\bcollab\w*|\beveryone (?:can )?(?:edits?|adds?|changes?)\b|\bco-?(?:edit|own|host|admin)\w*|\bjoint(?:ly)?\b|\bsame (?:list|note|doc\w*|cart|playlist|board|sheet|plan)\b|\bgroup (?:cart|list|order|playlist|note|plan)\b|\b(?:let )?us (?:all )?(?:edit|add|change|check|tick)\b|\bmultiple people\b/i, cards: [
    q("same", "Two people change the same thing at once. Whose stays?", "It'll happen the first time you're both using it.", ["The last one, and both see what changed|The last change stays, and both can see what changed.|+history", "One at a time|Only one person can change it at a time."]),
    q("remove", "Who can remove what someone else added?", "Someone will clean up, and someone else will be hurt.", ["Anyone, and it shows who|Anyone can remove anything, and it shows who did.|+history", "Only the person who added it|Only the person who added something can remove it."]),
    q("undo", "Can it be brought back?", "One wrong swipe, and it's gone for everyone.", ["For a few seconds|They can undo it for a few seconds.", "For 30 days|Anything removed can be brought back for 30 days.|+bin"]),
    q("closed", "Who decides when it's final?", "Someone adds one more thing after it's been ordered.", ["The person who started it|The person who started it decides when it's final.", "Everyone says they're done|It's final when everyone says they're done."], (x) => /cart|order|plan|trip|book|submit/i.test(x.t)),
    q("leaves", "What happens to someone's things when they leave?", "Half of the list was theirs.", ["They stay, with the name|What they added stays, with their name.", "They go with them|What they added goes with them."]),
  ] },
  { id: "leaves", name: "someone leaves or isn't there any more", weight: 3.1,
    words: /\b(?:leaves?|leaving|left|quits?|exits?|exited|kick\w*|graduat\w+|pass(?:es|ed)? out|break ?up|broke up|breakup|my ex\b|unfriend\w*|resign\w*|deactivat\w*|dies|died|passed away|death|inactive|abandon\w*|drops? out|backs? out|bails?|uninstall\w*)\b|\bdelet\w+ (?:my |their |the |his |her )?account\b/i, not: /\bleaves? (?:it|them|this) \b|\b(?:is|are|how much|how many|money|amount|balance|time|days?) (?:is |are )?left\b|\bwhere (?:they|he|she|i|we) left\b|\bleaves? (?:the )?(?:house|home|office|room|class)\b|\b(?:approve|reject|take|apply|grant)\w* (?:the |my |for |a )?leaves?\b|\bleave (?:request|application|letter|balance)\b|\b(?:sick|casual|medical) leave\b|\bleaves? (?:a |the )?(?:note|review|comment|message|parcel|it at)\b|\b\d+ left\b|\bleft (?:over|side|swipe)\b/i, cards: [
    q("theirs", "What happens to what they added?", "Their photos, messages and notes are mixed with everyone else's.", ["It stays, with their name|What they added stays, with their name.", "It stays, without their name|What they added stays, but without their name.", "They choose when they leave|They choose what goes with them when they leave."]),
    q("owes", "What if they still owe something?", "Leaving is the easiest way not to pay.", ["They can't leave until it's settled|They can't leave until it's settled.", "They can, and the debt stays|They can leave, and what they owe stays on record."], (x) => x.money),
    q("boss", "What if the one who leaves was in charge?", "Now nobody can add people or change anything.", ["The person who's been there longest takes over|The person who's been there longest takes over.", "They have to pick someone first|They have to pick someone before they can leave."]),
    q("sees", "What can they still see after they go?", "Old messages, new photos, or where everyone is.", ["Nothing|After they leave, they see nothing.", "Everything up to that day|They can still see everything up to the day they left."]),
    q("return", "Can they come back, and do they get it all back?", "People leave angry and return two days later.", ["Yes, like someone new|They can come back, but they start like someone new.", "Yes, with everything, for 30 days|Within 30 days, they get everything back."]),
    q("told", "Are the others told?", "A quiet exit hurts less, but someone may be counting on them.", ["Yes, one line|The others see one line saying they left.", "Only the one in charge|Only the person in charge is told."]),
    q("place", "Who fills their place?", "The others planned around them.", ["Nobody, it carries on with fewer|It carries on with fewer people.", "The next person waiting|The next person waiting is asked.|+waitlist"], (x) => /team|match|game|trip|ride|group|squad|play|pool/i.test(x.t)),
  ] },
  { id: "devices", name: "used on more than one device", weight: 3.2,
    words: /\b(?:two|2|multiple|many|all|both|other|another|different|more than one|several) (?:of )?(?:my |their )?(?:phones?|devices?|laptops?|screens?|logins?)\b|\b(?:phone|mobile)\b.{0,16}\b(?:laptop|web|tv|watch|tablet|ipad|pc)\b|\b(?:laptop|web|tv|watch|tablet|ipad|pc)\b.{0,16}\b(?:phone|mobile)\b|\blogg?(?:ed)? ?in (?:on|from|at)\b|\bacross devices\b|\bscreen shar\w+/i, cards: [
    q("newest", "Which one is right when they show different things?", "One was used on the metro, with no signal.", ["The one used last|The one used last is right.", "It asks|It shows both and asks which one is right."]),
    q("ring", "Do all of them ring?", "Five devices buzz for one message.", ["Only the one in use|Only the one they're using rings.", "All, until one is opened|All of them ring until it's opened on one.|+alerts"]),
    q("many", "How many can be signed in?", "One account is soon used by a whole floor.", ["Two|Two devices can be signed in at once.", "No limit, and there's a list|There's no limit, and they can see a list of devices."]),
    q("lost", "How do they sign out one they don't have any more?", "A shared lab computer, or a phone that was stolen.", ["From any other one|They can sign out any device from another one.", "It signs out after a week|A device that isn't used for a week is signed out."]),
    q("same", "What if both are used in the same minute?", "It's playing here, and someone presses play there.", ["The newer one takes over|The newer one takes over, and the other says so.", "Both keep going|Both keep going."]),
  ] },
  { id: "closed", name: "has to work while the app is closed", weight: 3,
    words: /\bbackground\b|\bapp (?:is |was )?(?:closed|killed|not open)\b|\bwithout opening\b|\balways (?:on|running)\b|\bscreen (?:is )?(?:off|locked)\b|\block ?screen\b|\bbattery\b|\breal[- ]?time\b|\blive (?:location|track\w*|status|score\w*|map|count)\b|\bcontinuous\w*|\bkeeps? track\w*|\bstep count\w*|\bwake\b|\balarms?\b/i, cards: [
    q("killed", "What if the phone closes the app to save battery?", "Many Android phones do that after a few minutes.", ["They're told how to allow it|At the start, they're shown how to allow it.", "It says when it stopped|It shows the time it stopped working."]),
    q("know", "How do they know it's still on?", "They'll find out when it was needed and didn't work.", ["A small sign at the top of the phone|While it's on, there's a small sign at the top of the phone.", "A message when it stops|They get a message if it stops.|+alerts"]),
    q("gap", "What shows for the time it missed?", "A guess looks like a fact.", ["A gap|The missing time shows as a gap.", "The last thing we knew, and when|It shows the last thing it knew, and when that was."]),
    q("ends", "When does it stop by itself?", "They'll forget, and it runs all night.", ["When the thing is over|It stops by itself when it's over.", "After 2 hours|It stops by itself after 2 hours."]),
    q("battery", "How much battery is that worth?", "If the phone is dead by 4 pm, they delete the app.", ["Check once every few minutes|It checks once every few minutes.", "All the time, only while it matters|It checks all the time, but only while it matters."]),
  ] },
  { id: "outsider", name: "some people don't have the app", weight: 3.2,
    words: /\b(?:don'?t|doesn'?t|without|not|no) (?:have |having |install\w* |using |on |need )?(?:the |this |our |an? |to )?(?:app|install\w*|account|sign ?up|login)\b|\b(?:a|the|by|via|with a|share) links?\b|\bnon[- ]?(?:users?|members?|app)\b|\bguests?\b|\boutsiders?\b|\bnot (?:registered|on the app)\b|\b(?:on|via|through|to) (?:whats ?app|sms|email)\b|\bvisitors?\b/i, cards: [
    q("cando", "What can they do without an account?", "If it's only \"look\", the others end up doing it for them.", ["Only look|Without an account, they can only look.", "Look and answer|Without an account, they can look and answer, with a name."]),
    q("forward", "What if the link is passed on to someone else?", "It ends up in a group of 200 people.", ["Anyone with the link gets in|Anyone with the link can open it.", "It works for one person|Each link works for one person.|+code"]),
    q("ends", "When does the link stop working?", "It'll still be in that chat next year.", ["When it's over|The link stops when it's over.", "After a day|The link stops after a day."]),
    q("who", "How do we know who they are?", "\"Rahul\" could be any of six Rahuls.", ["The name they type|We show the name they type.", "A code to their phone|They confirm their number with a code.|+code"]),
    q("later", "If they sign up later, does it become theirs?", "They'll have done half of it as a guest.", ["No, they start new|If they sign up later, they start new.", "Yes, with the same number|If they sign up with the same number, it becomes theirs."]),
    q("spam", "How often can someone who never joined be messaged?", "They didn't ask for any of this.", ["Once|They get one message.", "Until they say stop|They get messages until they say stop."]),
  ] },
  { id: "changed", name: "it changes after people relied on it", weight: 3.1,
    words: /\b(?:edit|chang|updat|modif|correct|switch|swap|add)\w*\b.{0,36}\bafter\b|\bafter\b.{0,30}\b(?:submit\w*|submission|approv\w*|paid|paying|payment|plac\w+|post(?:ed|ing)|publish\w*|vot(?:ed|ing)|book(?:ed|ing)|confirm\w*|appl(?:ied|ying)|start(?:ed|s|ing)?|sent|sending|grad(?:ed|ing)|check ?out|deadline)\b|\balready (?:submitted|paid|approved|posted|booked|applied|published|confirmed|started|bought|ordered|graded|voted|joined)\b|\blast[- ]?minute\b|\breschedul\w+|\bpostpon\w+/i, cards: [
    q("told", "Who has to be told that it changed?", "Someone planned around the old one.", ["Everyone who saw the old one|Everyone who saw the old one is told.|+alerts", "Only people it affects|Only the people it affects are told.|+alerts"]),
    q("old", "Can people still see what it was before?", "\"It never said that\" is hard to answer without it.", ["A line saying it was changed, and when|It says that it was changed, and when.", "All the old versions|People can open the old versions.|+history"]),
    q("again", "Does anyone have to agree again?", "They said yes to something else.", ["No, but they can drop out|Nobody has to agree again, but they can drop out for free.", "Yes, everyone|Everyone has to agree again.|+approve"]),
    q("acted", "What if someone already acted on the old one?", "They bought the ticket, or did the work.", ["What they did still counts|What they did because of the old one still counts.", "We sort it out by hand|Our team sorts it out with them.|+admin"]),
    q("until", "Until when can it still be changed?", "One minute before it starts is a change too.", ["Until a day before|It can be changed until a day before.", "Until someone starts on it|It can be changed until someone starts on it."]),
    q("diff", "What if the new one costs more or less?", "They've already paid.", ["Only changes with the same price|Only changes that cost the same are allowed.", "They pay or get back the difference|They pay the difference, or get it back.|+money"], (x) => x.money),
    q("many", "How many times can it be changed?", "After the third change, nobody reads the message.", ["Once|It can be changed once.", "As often as they like|It can be changed as often as they like."]),
  ] },
  { id: "past", name: "about something that already happened", weight: 3,
    words: /\byesterday\b|\blast (?:week|month|night|sem\w*|year|time)\b|\bforg[oe]t\w*\b(?! (?:my |the )?(?:password|pin|it)| about)(?<!and forget)|\bback[- ]?dat\w+|\bmissed\b|\bold (?:records?|entries|marks|bills?|orders?|data)\b|\bretro\w*|\bcorrect (?:my |the |an? )?(?:attendance|marks|record|entry|mistake)\b|\bwrong(?:ly)? (?:marked|entered|entry|marks|attendance|charged)\b|\bpast (?:entr|date|day|order|record)\w*/i, cards: [
    q("far", "How far back can they go?", "Someone will fix a whole semester the night before the results.", ["Three days|They can go back three days.", "Until the month is closed|They can go back until the month is closed."]),
    q("mark", "Does it show that it was added later?", "Otherwise nobody can tell a record from a story.", ["Yes, with the date|It shows that it was added later, and when.", "No|It looks like any other."]),
    q("totals", "What happens to totals people have already seen?", "The bill was sent, or the winner was announced.", ["They stay, and the fix goes in the next one|Totals already shown stay, and the fix goes in the next one.", "They change, with a note|The totals change, with a note.|+history"]),
    q("agree", "Who has to agree to it?", "It changes something the other person was sure about.", ["Nobody, it's their own|Nobody, it's only about them.", "The person it affects|The person it affects has to agree.|+approve"]),
    q("proof", "What do they have to show?", "\"I was there\" is all they'll say.", ["A reason|They give a reason.", "Something to back it up|They add something that shows it.|+photos"]),
    q("often", "What stops it becoming a habit?", "Why do it on time if you can fix it later?", ["Twice a month|They can do it twice a month.", "Nothing for now|There's no limit yet."]),
  ] },
  { id: "undo", name: "undoing something that had effects", weight: 2.8,
    words: /\bundo\w*|\brevert\w*|\brevers\w+|\brestor\w+|\b(?:get|bring|take|got) (?:it |them |my \w+ |money |the \w+ )?back\b|\broll ?back\b|\brecover\w*|\bby (?:mistake|accident)\b|\baccidental\w*|\b(?:give|take|get)\b.{0,30}\bback (?:to|from) (?:everyone|all|everybody)\b|\bwrong (?:number|person|account|upi|group|chat|one|address)\b/i, cards: [
    q("else", "What else changed because of it?", "A message went out, points were given, or someone started working.", ["Only the thing itself goes back|Only the thing itself goes back. The rest stays.", "Everything it caused goes back too|Everything it caused goes back too.|+history"]),
    q("moved", "What if the other person has already used it?", "The money is spent, or the seat is taken.", ["Then it's too late, and they're told|If it's been used, it's too late and they're told.", "The other person has to agree|The other person has to agree to give it back.|+approve"]),
    q("until", "How long can they still do it?", "Keeping everything forever costs space, and trust.", ["A few seconds|They can undo it for a few seconds.", "30 days|They can undo it for 30 days.|+bin"]),
    q("who", "Who can do it?", "One person's mistake is another person's work.", ["Only the one who did it|Only the person who did it can undo it.", "Anyone, and it shows|Anyone can undo it, and it shows who did.|+history"]),
    q("sure", "How do we stop it happening in the first place?", "A good question before is cheaper than an undo after.", ["Show the name and ask once|Before it happens, they see the name and are asked once.", "A few seconds before it goes|It waits a few seconds before it really happens."]),
    q("told", "Is the other side told?", "They saw it arrive, and now it's gone.", ["Yes, with one line|The other side sees one line about it.|+alerts", "No|The other side isn't told."]),
  ] },
  { id: "repeats", name: "happens again by itself", weight: 2.7,
    words: /\brecurring\b|\bauto[- ]?(?:pay\w*|renew\w*|split\w*|order\w*|deduct\w*|debit\w*|book\w*|send\w*|repeat\w*)\b|\bevery (?:day|week|month|year|night|morning|sunday|monday|tuesday|wednesday|thursday|friday|saturday|weekend|sem\w*|\d+)\b|\b(?:daily|weekly|monthly|yearly)\b|\beach (?:day|week|month)\b|\bautomatically (?:pay|book|order|send|renew|split|deduct)\w*\b|\bon repeat\b/i, not: /\b(?:per|max|only|limit)\b/i, cards: [
    q("changed", "What if something has changed since last time?", "The price went up, or the shop closed.", ["It stops and asks|If something changed, it stops and asks.|+alerts", "It goes ahead, up to a limit|It goes ahead if the change is small."]),
    q("fails", "What if it doesn't work one time?", "They won't be looking, because it always works.", ["They're told, and it tries once more|They're told, and it tries once more the next day.|+alerts", "That time is skipped|That time is skipped, and they're told.|+alerts"]),
    q("before", "Are they told before it happens?", "A surprise on the 1st is how people lose trust.", ["A day before|They're told a day before.|+alerts", "Only after|They're told after it happens.|+alerts"]),
    q("byhand", "What if they already did it by hand?", "Then it happens twice.", ["They skip that time themselves|They have to skip that time themselves.", "The app notices|The app notices and skips that time.|+history"]),
    q("stop", "How do they stop it, and what about one that's on its way?", "They press stop on the day it goes.", ["The next one is stopped|The one on its way still happens, and the next one doesn't.", "That one too, until the last minute|It can be stopped until the last minute."]),
    q("dates", "What about the 31st, holidays and exam weeks?", "Not every month has a 31st.", ["The last day of the month|If the day doesn't exist, it's the last day of the month.", "They can skip dates|They can mark dates to skip.|+calendar"], (x) => /month|bill|rent|salary/i.test(x.t)),
  ] },
  { id: "expires", name: "only for a limited time", weight: 2.7,
    words: /\bexpir\w+|\bvalid (?:for|till|until|only)\b|\bdisappear\w*|\bvanish\w*|\blast date\b|\bdeadlines?\b|\b(?:till|until|before|by) (?:midnight|\d+ ?(?:am|pm))\b|\bfor (?:only |just )?\d+ ?(?:min\w*|hours?|hrs?|days?|h)\b|\b(?:with)?in \d+ ?(?:min\w*|sec\w*|hours?|hrs?|days?)\b|\bcount ?down\b|\b24 ?(?:h|hrs?|hours?)\b|\bauto[- ]?(?:delete|close|expire)\w*\b|\btime limit\b|\btimed\b|\bafter \d+ ?(?:min\w*|hours?|hrs?|days?|am|pm)\b|\bone[- ]time\b|\bruns? out\b/i, cards: [
    q("middle", "What if they're in the middle of it when time runs out?", "They pressed \"send\" at 11:59:58.", ["They can finish what they started|If they've started, they can finish.", "It closes, and what they did is saved|It closes, and what they did so far is saved."]),
    q("clock", "Whose clock decides?", "Phones can be a few minutes off, or in another country.", ["Ours|Our clock decides.", "The time where they are|The time where they are decides."]),
    q("after", "What do they see when it's over?", "\"Not found\" looks like something broke.", ["That it's over, and since when|They see that it's over, and since when.", "What they can do instead|They see that it's over, and what they can do instead."]),
    q("more", "Can anyone give more time?", "The server was down for an hour, or someone was ill.", ["No|Nobody can give more time.", "One person, and it shows|One person can give more time, and everyone can see it.|+admin"]),
    q("warn", "Are they warned before it ends?", "They thought it was tomorrow.", ["Once, an hour before|They're told an hour before.|+alerts", "No|They aren't warned."]),
    q("kept", "What can people still keep after it's gone?", "A screenshot takes one second.", ["We say that screenshots are possible|They're told that people can take screenshots.", "The sender is told about screenshots|The sender is told when someone takes a screenshot.|+alerts"], (x) => /disappear|vanish|delete|story|once|photo|message/i.test(x.t)),
    q("ourcopy", "Do we still have it after that?", "Gone from the screen isn't gone from the server.", ["No, it's deleted for good|It's deleted from everywhere.", "For 30 days, in case of a complaint|We keep it for 30 days, in case of a complaint.|+admin"], (x) => /disappear|vanish|delete|once/i.test(x.t)),
  ] },
  { id: "limit", name: "there's a limit for each person", weight: 2.6,
    words: /\bmax(?:imum)?\b|\blimit\w*\b|\bat ?most\b|\bonly (?:once|twice|one|two|\d+)\b|\bnot more than\b|\bno more than\b|\b\d+ (?:times?|x) (?:per|a|every|in)\b|\bonce (?:per|a|every|in)\b|\bper (?:person|day|week|month|student|user|head|account|sem\w*)\b|\bquota\b|\bcap(?:ped)? (?:at|of|on)\b|\b(?:\d+|one|two|three|1) .{0,18}(?:allowed|free) (?:every|per|a|each)\b/i, cards: [
    q("reset", "When does the count start again?", "Seven days from the first one, or every Monday?", ["Every Monday, or on the 1st|The count starts again every Monday, or on the 1st.", "Counted back from now|It counts what they did in the days before now."]),
    q("cancelled", "Does one that was cancelled still count?", "They cancelled a minute later, and now they have none left.", ["No, they get it back|If it's cancelled, they get it back.", "Only if it was cancelled in time|They get it back only if they cancelled in time."]),
    q("middle", "What if they reach it in the middle of something?", "Halfway through is the worst moment to stop someone.", ["They can finish this one|They can finish what they started.", "It stops there|It stops when the limit is reached."]),
    q("person", "Is it per person, per phone or per room?", "Three roommates share one phone, or one person has three accounts.", ["Per account|It's counted for each account.", "Per phone number|It's counted for each phone number."]),
    q("around", "What stops them using a friend's account?", "The friend doesn't need theirs this week.", ["Nothing for now|Nothing stops them yet.", "They show who they are when they come|The name is checked when they come.|+checkin"]),
    q("more", "Who can allow one more?", "There's always a good reason.", ["Nobody|Nobody can allow more.", "One person, and it shows|One person can allow more, and it shows.|+admin"]),
    q("shows", "Do they see how much is left before they reach it?", "\"Not allowed\" out of nowhere feels like a bug.", ["Yes, always|They always see how much is left.", "When one is left|They're told when one is left."]),
  ] },
  { id: "reward", name: "people get something for it", weight: 2.6,
    words: /\brefer\w*\b|\brewards?\b|\bpoints\b|\bcoins\b|\bbadges?\b|\bstreaks?\b|\bleader ?boards?\b|\brank(?:s|ed|ing)?\b|\bfree (?:month|trial|meal|ride|coffee|entry|delivery)\b|\bearn\w*\b|\bcash ?back\b|\bprizes?\b|\bcontests?\b|\bcompet\w+|\bchalleng\w+|\bwinners?\b|\bcredits?\b|\blucky draw\b|\bgiveaway\b/i, cards: [
    q("cheat", "How would someone cheat, and who'd notice?", "If there's something to win, someone will try on day one.", ["One prize per phone number|Each phone number counts once.", "Anything unusual is checked by hand|Our team checks anything unusual.|+admin"]),
    q("undone", "If it's cancelled later, is the reward taken back?", "Buy, get the points, return it, keep the points.", ["It only counts after a week|The reward comes after a week, once it can't be cancelled.", "Yes, it's taken back|If it's cancelled, the reward is taken back."]),
    q("day", "When does a day end?", "Someone does it at 12:05 at night and calls it today.", ["At midnight|A day ends at midnight.", "At 4 in the morning|A day ends at 4 in the morning."], (x) => /streak|day|daily/i.test(x.t)),
    q("breaks", "What if they miss it for a good reason?", "Fever, exams, or the app was down.", ["It breaks|If they miss it, it breaks.", "One free miss a month|They get one free miss a month."], (x) => /streak|daily|challenge|every/i.test(x.t)),
    q("same", "What if the same people always win?", "Everyone else stops trying in the second week.", ["It starts again every month|It starts again every month.", "People see only those near them|People see only those just above and below them."], (x) => /leader|rank|compet|challenge|contest|win/i.test(x.t)),
    q("tie", "What if two people have the same score?", "There's one prize.", ["Whoever got there first|Whoever got there first wins.", "Both win|Both win."], (x) => /leader|rank|compet|challenge|contest|win|prize/i.test(x.t)),
    q("ends", "Do they run out, and what are they worth?", "Unused points are money you still owe.", ["They run out after 6 months|They run out after 6 months, and people are told before.|+alerts", "They never run out|They never run out."], (x) => /point|coin|credit|cash ?back/i.test(x.t)),
    q("pays", "Who pays for the reward?", "It adds up quicker than you'd think.", ["Nobody, it's only for show|It's only for show.", "We do, up to a limit|We pay for it, up to a limit each month.|+money"]),
  ] },
  { id: "personal", name: "it shows something personal", weight: 2.7,
    words: /\bsalar(?:y|ies)\b|\b(?:my|their|his|her|exam|test|internal|student'?s?|everyone'?s?|see) marks\b|\bcgpa\b|\bgpa\b|\bgrades?\b|\bmedical\b|\bmental health\b|\bperiods?\b|\btherap\w+|\blive location\b|\blocation\b|\bhome address\b|\bphone numbers?\b|\baadhaar\b|\bwho (?:viewed|saw|visited|opened|liked|checked|read)\b|\blast seen\b|\bseen by\b|\bread receipts?\b|\bblue ticks?\b|\btrack(?:s|ing)? (?:my |your |his |her |their |someone|friends?|kids?|where)\w*|\bwhere (?:my \w+|they|he|she|everyone|people|i) (?:is|are|am|go|goes|went)\b|\bprivate\b|\bprivacy\b|\bpersonal\b|\bstalk\w*/i, cards: [
    q("agreed", "Did the person it's about agree to it?", "They signed up for something else.", ["They turn it on themselves|It's off until the person turns it on.", "They're told, and can turn it off|It's on, they're told, and they can turn it off.|+hide"]),
    q("who", "Who exactly can see it?", "\"Friends\" includes people they added three years ago.", ["People they pick|Only people they pick can see it.|+hide", "Everyone in the group|Everyone in the group can see it."]),
    q("odd", "What do others see when it's turned off?", "\"Hidden\" says something too.", ["The same as when there's nothing|Off looks the same as when there's nothing to show.", "That it's off|Others see that it's off."]),
    q("exact", "How exact is it?", "\"Near campus\" helps. A dot on their window is different.", ["Rough|It shows only roughly.", "Exact, for a short time|It's exact, but only for a short time."]),
    q("ways", "If I can see yours, can you see mine?", "It feels fair, and it stops people from looking just to look.", ["Yes, always both ways|It always works both ways.", "No|One can see without being seen."]),
    q("misuse", "How could an angry ex use this?", "Think of the worst person who could have it.", ["Blocking hides everything at once|Blocking someone hides everything at once.", "We tell them who looked|They can see who looked.|+history"]),
    q("long", "How long is it kept?", "Yesterday's place is a pattern after a month.", ["Only what's true now|Only what's true now is kept.", "30 days|It's kept for 30 days."]),
  ] },
  { id: "strangers", name: "people who don't know each other", weight: 2.6,
    words: /\bstrangers?\b|\brandom (?:people|person|guy|user)\b|\bnearby (?:people|students|users)\b|\bmeet(?:s|ing)? (?:up|new|someone|people|in person)\b|\bsecond ?hand\b|\bbuyers?\b|\bsellers?\b|\brent(?:ing)? out\b|\blend\w*\b|\bborrow\w*\b|\bcar ?pool\w*|\bmatch(?:es|ing|ed)? (?:with|people|me|students)\b|\bfind (?:a |an |some |someone|people|other)?.{0,12}(?:partner|roommate|flatmate|buddy|people|tutor|mentor|player|student)s?\b|\bpool(?:ing)?\b|\bjuniors?\b.{0,20}\bseniors?\b|\bseniors?\b.{0,20}\bjuniors?\b/i, cards: [
    q("real", "How do they know the other person is real?", "A name and a photo take two minutes to invent.", ["College email only|Only people with a college email can join.|+login", "An ID that's checked once|Their ID is checked once.|+admin"]),
    q("before", "What do they see about each other before they say yes?", "Too little feels unsafe, and too much is unsafe.", ["First name, course and ratings|They see a first name, the course and ratings.", "Everything on the profile|They see the whole profile."]),
    q("contact", "When do phone numbers or places show?", "A number can't be taken back once it's seen.", ["Never, they chat in the app|Numbers never show. They chat in the app.|+chat", "After both say yes|They show after both say yes."]),
    q("noshow", "What if one of them doesn't turn up?", "The other took a bus to get there.", ["It shows on their profile|It shows on their profile.", "Three times, and they're out|After three times, they can't use it any more.|+admin"]),
    q("different", "What if it isn't what was promised?", "The book is missing pages, or the photo is ten years old.", ["They look first, then pay|They look at it before anyone pays.", "They can report it within a day|They can report it within a day.|+report"]),
    q("unsafe", "What if someone feels unsafe?", "They need a way out that the other person doesn't see.", ["Block and report in one tap|They can block and report in one tap.|+report", "They can share where they are|They can share where they are with a friend.|+place"]),
  ] },
  { id: "handover", name: "something real changes hands", weight: 2.4,
    words: /\bpick(?:s|ed|ing)?[- ]?up\b|\bdrop(?:s|ped)?[- ]?off\b|\bhand(?:s|ed|ing)? (?:it )?over\b|\bcollect(?:s|ed|ing)?\b|\bguard\b|\blockers?\b|\bgate\b|\bparcels?\b|\bcouriers?\b|\bkeys?\b|\bleav(?:e|es|ing) (?:it |the \w+ )?(?:at|with)\b|\bborrow\w*|\blend\w*|\brent(?:ing)? (?:out|a|an|my|it|books?|cycles?)\b|\breturn(?:s|ed|ing)? (?:the|it|my|a)\b|\blost\b.{0,12}\bfound\b/i, cards: [
    q("right", "How do we know the right person took it?", "\"I'm his roommate\" is enough for most guards.", ["They say a code|They say a code that only they have.|+code", "Someone writes down the name|The name is written down.|+records"]),
    q("damage", "What if it's damaged or something is missing?", "Each will say it was like that when they got it.", ["A photo when it changes hands|A photo is taken when it changes hands.|+photos", "They check it together|Both check it when it changes hands."]),
    q("between", "Who's responsible while it's in between?", "It sat at the gate for two days.", ["Whoever has it|Whoever has it is responsible.", "The sender, until it's collected|The sender is responsible until it's collected."]),
    q("nobody", "What if nobody comes for it?", "The shelf is full by Friday.", ["It goes back after 3 days|After 3 days, it goes back.", "A reminder every day, then it goes back|They're reminded every day, and it goes back after a week.|+alerts"]),
    q("late", "What if it comes back late, or never?", "Someone else was waiting for it.", ["A reminder|They get a reminder.|+alerts", "A fee for each day|They pay a fee for each day.|+money"], (x) => /borrow|lend|rent|return|cycle|book/i.test(x.t)),
  ] },
  { id: "bulk", name: "goes to many people at once", weight: 2.5,
    not: /\bunsend|\bdelet\w* .{0,20}for everyone|\bremov\w* .{0,20}for everyone|\brecall/i,
    words: /\b(?:to |for |tell |notify |all )(?:everyone|everybody|all (?:students|users|members|people|batches|customers|hostellers?|the \w+|my \w+))\b|\bwhole (?:class|college|batch|hostel|group|campus|floor|team|society)\b|\bentire \w+\b|\bmass (?:message|mail|email)\w*|\bbulk\b|\bbroadcast\w*|\bblast\b|\bhundreds\b|\bthousands\b|(?<!first )\b\d{3,} (?:people|students|users|members|customers)\b|\bannounce\w*|\beveryone at (?:once|the same time)\b/i, cards: [
    q("allowed", "Who's allowed to send to everyone?", "One bored person can wake up a whole campus.", ["A few named people|Only a few named people can.|+admin", "Anyone, after a check|Anyone can, after someone checks it.|+approve"]),
    q("mistake", "What if it's sent by mistake?", "It's on 2,000 phones in four seconds.", ["It waits one minute before it goes|It waits one minute, and can be stopped.", "A second message with the correction|A correction is sent after it.|+alerts"]),
    q("reached", "How do we know who got it?", "\"I never got it\" is hard to argue with.", ["We count how many were sent|We see how many were sent.", "Each person taps \"seen\"|Each person taps \"seen\", and there's a list.|+records"]),
    q("half", "What if it reaches only half of them?", "Sending it again means half get it twice.", ["Only the rest get it again|Only those who didn't get it are sent it again.", "Everyone gets it again|Everyone gets it again."]),
    q("rush", "What if they all open it in the same minute?", "That's when it goes down.", ["It goes out in groups|It goes out in groups, a few minutes apart.", "The page is kept very simple|The page is kept very simple, so it opens for everyone."]),
    q("often", "How many before people mute it?", "Then they miss the one that matters.", ["One a day|At most one a day.", "Urgent ones look different|Urgent ones look and sound different.|+alerts"]),
    q("replies", "Where do the replies go?", "One question with 300 answers.", ["Nobody can reply|Nobody can reply.", "To one person or page|Replies go to one place, where someone reads them.|+admin"]),
  ] },
  { id: "punish", name: "someone gets punished for something", weight: 2.7,
    words: /\bban(?:s|ned|ning)?\b|\bsuspend\w*|\bstrikes?\b|\bcaught\b|\bcheat(?:s|ing|ers?)\b|\bfin(?:e|es|ed)\b|\bpenalt\w+|\bblack ?list\w*|\btoxic\b|\babus\w+|\bmoderat\w+|\bkick(?:s|ed)? (?:out|them|him|her|someone|people)\b|\breport(?:s|ed|ing)?\b.{0,20}\b(?:users?|people|person|someone|sellers?|times|driver|post|profile|account|player)\b|\bif (?:\d+|many|enough|multiple) (?:people|users|reports)\b|\bblock(?:s|ed)? (?:if|after|when)\b/i, cards: [
    q("gang", "What if people report someone just to get rid of them?", "Ten friends can do that in five minutes.", ["Someone looks before anything happens|Nothing happens until someone looks at it.|+admin", "Hidden at 5 reports, then checked|At 5 reports it's hidden, and someone checks it within a day.|+admin"]),
    q("told", "Are they told what they did?", "\"You broke the rules\" teaches nothing.", ["Yes, which rule and which post|They're told which rule, and what broke it.|+alerts", "Only that it happened|They're only told that it happened."]),
    q("appeal", "How can they say it was a mistake?", "It will be, one time in ten.", ["One message, answered in 3 days|They can write once, and get an answer in 3 days.|+admin", "They can't|They can't ask again."]),
    q("long", "How long does it last?", "Forever is a long time for one bad joke.", ["A day, then a week, then for good|A day the first time, then a week, then for good.", "For good|It's for good."]),
    q("back", "What stops them coming back with a new account?", "It takes two minutes.", ["The same number can't join|The same phone number can't join again.", "Nothing for now|Nothing stops them yet."]),
    q("money", "What happens to money or work they had here?", "A ban can also be a theft.", ["They get it back|They get back what's theirs.", "It's kept until it's sorted out|It's kept until it's sorted out."], (x) => x.money || /seller|driver|freelanc/i.test(x.t)),
  ] },
  { id: "merge", name: "two of the same become one", weight: 3,
    words: /\bmerg\w+|\bduplicat\w+|\btwo accounts?\b|\b2 accounts?\b|\bsame (?:person|contact|item|bill|question|complaint) (?:twice|again)\b|\blink\w* .{0,14}accounts?\b|\bimport\w*|\bmigrat\w+|\bmov(?:e|ing) .{0,20}\bfrom (?:another|other|whats ?app|excel|old|google|my old)\b|\bcombin\w+ (?:two|2|both|my|all)\b/i, cards: [
    q("same", "How do we know they're the same?", "Two people can both be called Rahul Sharma.", ["They say so|They choose which two belong together.", "The app suggests, they confirm|The app suggests it, and they confirm."]),
    q("wins", "When the two disagree, which one is right?", "Two names, two addresses, two balances.", ["The newer one|The newer one is right.", "They choose, line by line|They choose for each difference."]),
    q("undo", "Can it be undone?", "It looked like the same person until the messages were mixed.", ["No, and they're told before|It can't be undone, and they're told before.", "For 7 days|It can be undone for 7 days.|+bin"]),
    q("others", "What do other people see?", "Their friend suddenly has a different name and twice the photos.", ["The one that's left|Others see the one that's left.", "A line saying they're now one|Others see a line saying the two are now one."]),
    q("lost", "What doesn't come along?", "They'll notice a month later.", ["A list before they start|They see what won't come along before they start.", "Everything comes|Everything comes along."]),
    q("half", "What if it stops halfway?", "Half here, half there, and some of it twice.", ["Nothing changes until it's all ready|Nothing changes until all of it is ready.", "It carries on from there|It carries on from where it stopped."]),
  ] },
  { id: "remind", name: "reminds people until they act", weight: 2.3,
    words: /\bremind\w*|\bnag\w*|\bkeeps? (?:calling|ringing|sending|reminding|asking|bugging)\b|\balarms?\b|\bnotif\w+|\balerts?\b|\bwarn\w*|\bping\w*|\blet (?:me|them) know\b|\btell me (?:when|if|before)\b/i, cards: [
    q("done", "How does it know that it's done?", "Reminding someone who already did it is the quickest way to be muted.", ["They tick it|They tick it when it's done.", "It sees it by itself|The app sees it by itself.|+status"]),
    q("night", "What about at night, or in class?", "It rings in the exam hall.", ["Nothing from 10 pm to 8 am|Nothing comes from 10 pm to 8 am.", "They choose the hours|They choose the quiet hours.|+reminder"]),
    q("ignored", "What if they ignore it?", "The third one changes nothing, and the tenth annoys.", ["It stops after three|It stops after three.", "Someone else is told|After three, someone they chose is told.|+alerts"]),
    q("moved", "What if the thing was moved or cancelled?", "They get up at 6 for nothing.", ["The reminder moves with it|If it's moved or cancelled, so is the reminder.", "They change it themselves|They change it themselves."]),
    q("early", "How early does it come?", "Too early is forgotten, and too late is useless.", ["One hour before|It comes one hour before.", "They choose|They choose how early.|+reminder"]),
    q("many", "What if five come at the same time?", "They'll swipe them all away.", ["One message with all five|They come as one message.", "Each on its own|Each comes on its own."]),
  ] },
  { id: "price", name: "the price can change", weight: 2.6,
    words: /\bprices?\b.{0,16}\b(?:drops?|chang\w+|goes|increas\w*|ris\w+|falls?|lock\w*|high|low)\b|\bsurge\b|\bdynamic pric\w+|\block (?:the |in |my )?(?:price|fare)\b|\bcoupons?\b|\bdiscounts?\b|\boffers?\b|\bpromo\w*|\bhalf price\b|\bcheap\w*\b|\blowest price\b|\bbargain\w*|\bnegotiat\w*|\bbid\w*\b|\bauction\w*/i, cards: [
    q("moment", "Which price counts, the one they saw or the one when they pay?", "Those two can be ten minutes apart.", ["The one they saw, for 10 minutes|The price they saw counts for 10 minutes.", "The one when they pay|The price when they pay counts, and they see it before."]),
    q("stack", "Can two offers be used together?", "Someone will find the two that make it free.", ["No, the better one counts|Only one offer counts, the better one.", "Yes, up to half the price|They can be used together, up to half the price."], (x) => /coupon|discount|offer|promo|half/i.test(x.t)),
    q("returned", "If it's returned, what happens to the offer?", "They bought three to get the price of two, and return two.", ["They get back what they paid|They get back what they really paid for it.", "The offer is lost|The offer is taken off, and they get back the rest."], (x) => /coupon|discount|offer|promo|half|buy/i.test(x.t)),
    q("who", "Who pays for the difference?", "You, the shop or the driver. One of them hasn't agreed yet.", ["The seller|The seller pays for it.", "We do|We pay for it.|+money"]),
    q("abuse", "What stops one person using it again and again?", "A new email takes one minute.", ["Once per phone number|It works once for each phone number.", "Nothing for now|Nothing stops them yet."], (x) => /coupon|discount|offer|promo|student|first|new user/i.test(x.t)),
    q("last", "What if someone changes the price or bids in the last second?", "Everyone waits for the last second.", ["The time is up when it's up|Whatever came before the end counts.", "It goes on for 2 more minutes|A late change adds 2 minutes."], (x) => /bid|auction|bargain|negotiat/i.test(x.t)),
  ] },
  { id: "moneyback", name: "money goes back", weight: 2.5,
    words: /\brefund\w*|\bmoney ?back\b|\bget (?:my |their |the )?money\b|\bpart(?:ial|ly)? (?:refund|cancel|return)\w*|\bcancel\w* (?:one|some|only|part)\b|\bcharge ?back\b|\bcancel\w*\b.{0,30}\b(?:pay|paid|charge|fee|money)\w*/i, cards: [
    q("much", "How much comes back, and what decides it?", "The day before isn't the same as ten minutes before.", ["All of it, until a day before|All of it comes back until a day before, then nothing.", "Less, the later it is|Less comes back the later it is."]),
    q("fault", "Does it matter whose fault it was?", "If you cancelled it, they won't accept losing money.", ["If it's our fault, all of it|If it was our fault or the seller's, all of it comes back.", "It's the same for everyone|The same rule counts for everyone."]),
    q("way", "Where does it go?", "The card is gone, or a friend paid.", ["Back the way it came|It goes back the way it was paid.|+money", "To their balance here|It goes to their balance in the app.|+credit"]),
    q("some", "What if they only want part of it back?", "One ticket of four, or one item with an offer on all three.", ["All or nothing|They can only cancel all of it.", "Part of it, worked out again|They can cancel a part, and the price is worked out again."]),
    q("long", "How long does it take, and what do they see until then?", "\"Processing\" for a week means ten messages to you.", ["The date it should arrive|They see the date it should arrive.", "Straight away|It arrives straight away, and we carry the risk.|+credit"]),
    q("twice", "What stops the same thing being paid back twice?", "Two people press refund, or the button is pressed twice.", ["It can only happen once|Each payment can be paid back only once.|+history"]),
  ] },
  { id: "splitcost", name: "a cost is shared", weight: 2.3,
    words: /\bsplit\w*|\bshar(?:e|ing) (?:the )?(?:costs?|bills?|fares?|rent|expenses?)\b|\bdivid\w+|\bcontribut\w+|\bpool(?:ing)? money\b|\beach (?:pays?|person pays?)\b|\beveryone pays?\b|\bcollect(?:s|ing)? money\b|\bowes?\b/i, cards: [
    q("unequal", "Is it always split equally?", "One had water, and one had three beers.", ["Yes, equally|It's always split equally.", "They can change each share|They can change what each one pays."]),
    q("round", "Who pays the rupee that doesn't divide?", "₹100 between three leaves ₹1 over.", ["Whoever paid|Whoever paid takes what's left over.", "A different person each time|What's left over goes to a different person each time."]),
    q("unpaid", "What if someone doesn't pay?", "One friend has already paid for everyone.", ["It shows who hasn't|Everyone sees who hasn't paid.", "A reminder after 3 days|They're reminded after 3 days.|+alerts"]),
    q("backout", "What if someone drops out after it's split?", "The others' shares go up, and some have already paid.", ["The rest pay more, and are told|The rest is split again, and everyone is told.|+alerts", "They still owe their part|They still owe their part."]),
    q("dispute", "What if someone says their share is wrong?", "\"I left before dessert.\"", ["They tap \"not right\", and it waits|They tap \"not right\", and their share waits until it's fixed.", "The one who paid decides|The one who paid decides."]),
  ] },
  { id: "charge", name: "one person is in charge", weight: 2.2,
    words: /\b(?:only )?(?:the )?(?:admins?|owners?|hosts?|moderators?|leaders?|captains?|organi[sz]ers?|creators?|cr|class rep\w*)\b.{0,16}\b(?:can|decides?|has|gets?|should|will)\b|\bin charge\b|\bonly (?:the )?(?:admin|owner|host|leader|captain|creator|cr)\b/i, cards: [
    q("gone", "What if that person isn't there?", "Everyone is waiting for one phone.", ["It waits|It waits until they're back.", "A second person can do it|A second person can do it too.|+members"]),
    q("pass", "How is it handed to someone else?", "They graduate, or just stop caring.", ["They pick the next one|They pick who's next.", "The group votes|The group votes for the next one.|+poll"]),
    q("misuse", "What stops them using it unfairly?", "They'll remove someone after an argument.", ["Everyone sees what they did|Everyone can see what they did.|+history", "The others can overrule them|If half of the others disagree, it's undone.|+poll"]),
    q("more", "Can there be more than one?", "Two people will do opposite things.", ["No, one|There's only one.", "Up to three, and the last one counts|There can be three, and the last decision counts."]),
  ] },
  { id: "rating", name: "people judge each other's work", weight: 2.4,
    words: /\brat(?:e|es|ed|ing|ings)\b|\breviews?\b|\bfeedback\b|\bstars?\b|\bdownvot\w*|\bupvot\w*/i, cards: [
    q("who", "Who's allowed to, only people who really used it?", "The owner's cousins give it five stars.", ["Only people who used it|Only people who really used it can.", "Anyone|Anyone can."]),
    q("few", "What shows when there are only two?", "One angry person is half of the score.", ["\"New\", until there are five|It says \"New\" until there are five.", "The score, and how many|It shows the score, and how many there are.|+average"]),
    q("revenge", "What stops people paying back a bad one with a bad one?", "Both wait to see what the other says.", ["Both show at the same time|Neither shows until both are in, or after a week.", "Nothing for now|Nothing stops it yet."]),
    q("change", "Can they change it later?", "The problem was fixed the next day.", ["For a week|They can change it for a week.", "Any time, and it shows|They can change it at any time, and it shows."]),
    q("answer", "Can the other side answer?", "There are two sides to most bad reviews.", ["Once, under it|They can answer once, under it.", "No|They can't answer."]),
    q("fair", "What if it's about something they couldn't change?", "One star because it rained.", ["They pick what it's about|They pick what it's about, and only that counts.", "It counts like any other|It counts like any other."]),
  ] },
  { id: "others_work", name: "it's someone else's work", weight: 2.8,
    words: /\bsell(?:s|ing)? (?:my |their |old |class |handwritten )?(?:notes|assignments?|projects?|designs?|photos?|art\w*|beats?|music)\b|\bnotes\b.{0,24}\b(?:pay|paid|sell|₹|rs|rupees?|download|buy)\b|\bpirat\w+|\bcopyright\w*|\bplagiar\w+|\bprevious year papers?\b|\bpyqs?\b|\bcopied\b|\bcredit(?:s|ed)? (?:the )?(?:artist|author|creator|owner)\b|\bremix\w*/i, cards: [
    q("whose", "Whose work is it, and did they agree?", "The slides belong to the professor.", ["They say it's theirs|They confirm that it's their own work.", "Someone checks first|Someone checks it before it goes up.|+approve"]),
    q("down", "What if the owner wants it taken down?", "They'll write to you, not to the person who put it up.", ["It's hidden within a day|It's hidden within a day, and checked after.|+admin", "They sort it out themselves|They sort it out with each other."]),
    q("passon", "What stops one buyer passing it on?", "One pays, and forty get it.", ["Nothing, and we accept that|Nothing stops it, and we accept that.", "The buyer's name is on every page|The buyer's name is on every page."]),
    q("peek", "What do they see before they pay?", "They'll want their money back if it's not what they thought.", ["The first page|They see the first page.", "A list of what's in it|They see a list of what's in it, and ratings."], (x) => x.money),
    q("bad", "What if it's wrong or useless?", "They failed the test with it.", ["Money back within a day|They get their money back if they ask within a day.|+refund", "Only a rating|They can rate it.|+rating"], (x) => x.money),
    q("share", "How is the money divided, and when is it paid out?", "₹10 at a time costs more to send than it's worth.", ["Once a month, above ₹100|They're paid once a month, once they have ₹100.|+money", "Straight away|They're paid straight away.|+money"], (x) => x.money),
  ] },
  { id: "number", name: "people will rely on a number", weight: 2.4,
    words: /\bestimat\w+|\beta\b|\bhow (?:long|much|full|crowded|many|far|busy)\b|\bexpected\b|\baverage\b|\bcalculat\w+|\bscores?\b|\bpercent\w*|\bcarbon\b|\bcalories?\b|\bcount(?:s|ing|er)?\b|\blive (?:count|seats?)\b|\bcrowd\w*/i, cards: [
    q("from", "Where does the number come from?", "Someone types it, a sensor counts it, or it's a guess.", ["Someone enters it|Someone enters it.|+update", "It's worked out from what people do here|It's worked out from what people do in the app."]),
    q("wrong", "What happens when it's wrong?", "They came because it said \"empty\".", ["They can say it's wrong|They can say it's wrong, and it's checked.", "It shows how sure it is|It shows how sure it is."]),
    q("old", "How old can it be?", "Ten minutes ago is another world at lunch.", ["It shows the time|It shows when it was last updated.", "Hidden after 30 minutes|It's hidden when it's older than 30 minutes."]),
    q("exact", "Is it a number, or just low and high?", "\"37 people\" sounds exact, even when it's a guess.", ["Low, medium, high|It says low, medium or high.", "The number|It shows the number."]),
    q("counted", "What exactly is counted?", "Two people will count the same thing differently.", ["One rule, shown next to it|The rule is shown next to the number.", "It's explained on a help page|It's explained on a help page."]),
  ] },
  { id: "health", name: "someone's health depends on it", weight: 3.4,
    words: /\bmedicines?\b|\bdos(?:e|es|age)\b|\bpills?\b|\btablets?\b(?! ?(?:pc|and phone))|\bdoctors?\b|\bpatients?\b|\bprescription\w*|\ballerg\w+|\bdiabet\w+|\binsulin\b|\bclinic\b|\bhospital\b|\bsymptoms?\b/i, cards: [
    q("missed", "What does it say if they missed one, or aren't sure they did?", "The app shouldn't be the one to tell them to take another.", ["To ask their doctor or pharmacist|It tells them to ask their doctor or pharmacist.", "What the doctor wrote down for that|It shows what their doctor wrote down for that."], (x) => /medicine|dose|pill|tablet|insulin/i.test(x.t)),
    q("enters", "Who enters the details, and who checks them?", "One wrong zero is dangerous.", ["They enter it and see it once more|They enter it, and are shown it once more to check.", "The doctor or pharmacist enters it|The doctor or pharmacist enters it.|+admin"]),
    q("told", "Who else is told, and did they agree?", "Family wants to know. The person may not want them to.", ["Nobody, unless they choose someone|Nobody is told, unless they choose someone.", "One family member they pick|One person they pick is told.|+alerts"]),
    q("trust", "What if they follow it and it's wrong?", "The app was offline, or the list was old.", ["It says it isn't a doctor|It says clearly that it doesn't replace a doctor.", "It shows when it was last checked|It shows when it was last checked, and by whom."]),
    q("keep", "Where is it kept, and who can open it?", "It's the most private thing on the phone.", ["Only on their phone|It's kept only on their phone.", "With us, locked with a PIN|It's kept with us, and opens with a PIN.|+code"]),
    q("fails", "What if the reminder or the app fails that day?", "They stopped remembering it themselves.", ["A second way, like an SMS|If the app doesn't work, an SMS is sent.|+alerts", "They're told not to rely only on this|They're told not to rely only on this."]),
  ] },
  { id: "instead", name: "something else comes instead", weight: 2.8,
    words: /\bsubstitut\w*|\balternativ\w*|\bout of stock\b|\bnot available\b|\bunavailable\b|\bif .{0,24}\b(?:isn'?t|not|is ?not) (?:available|there|in stock)\b|\breplacement\b|\bbackup (?:option|person|plan|driver|teacher)\b|\bnearest (?:one|match|option)\b/i, cards: [
    q("who", "Who picks what comes instead?", "\"Similar\" means something else to each person.", ["They choose before|They choose what's okay before.", "The app or the shop picks|The app or the shop picks something close."]),
    q("more", "What if it costs more, or less?", "They said yes to the first price.", ["Never more than the first price|It never costs more than the first one.", "They pay the difference|They pay the difference, or get it back.|+money"]),
    q("silent", "What if they don't answer in time?", "Someone is standing at the shelf, waiting.", ["It's left out|If they don't answer, it's left out.", "The closest one is sent|If they don't answer, the closest one is sent."]),
    q("never", "What must never be replaced?", "Medicine, baby food, or something they're allergic to.", ["Things they mark|They can mark things that must never be replaced.", "A list we make|There's a list of things that are never replaced.|+admin"]),
    q("refuse", "Can they still say no when it arrives?", "It looked fine on the screen.", ["Yes, for free|They can say no when it arrives, for free.", "No, they agreed|They agreed, so it stays."]),
  ] },
  { id: "day", name: "depends on when a day starts", weight: 2.2,
    words: /\bmidnight\b|\btime ?zones?\b|\babroad\b|\bdifferent countr\w+|\bother countr\w+|\bus timings?\b|\bbirthdays?\b|\bresets? (?:daily|every|at)\b|\bnew year\b|\bper day\b|\bevery day\b|\bdaily\b/i, cards: [
    q("ends", "When does a day end?", "For someone up at 1 am, it's still today.", ["At midnight where they are|A day ends at midnight where they are.", "At 4 in the morning|A day ends at 4 in the morning."]),
    q("travel", "What if they're in another country?", "Their day starts when yours is half over.", ["The place they signed up from|It goes by the place they signed up from.", "Where they are now|It goes by where they are now."]),
    q("shown", "Which time do others see?", "\"9 pm\" is three different moments.", ["Their own|Everyone sees their own time.", "One time, with the place|Everyone sees one time, with the place next to it."]),
    q("late", "What if it reaches us after the day is over?", "They did it at 11:58, with no signal.", ["The time they did it counts|The time they did it counts.", "The time it reached us counts|The time it reached us counts."]),
  ] },
];

// More situations, and sharper questions for the first ones. Written after a round of practice ideas.
const more = (id, cards, words) => { const w = TWISTS.find((o) => o.id === id); w.cards.unshift(...cards.filter((c) => c.first)); w.cards.push(...cards.filter((c) => !c.first)); if (words) w.words = new RegExp(`${w.words.source}|${words.source}`, "i"); };
const f = (...args) => ({ ...q(...args), first: true });
const says = (rx) => Object.assign((x) => rx.test(x.t), { close: true });

TWISTS.push(
  { id: "passon", name: "it goes to someone else", weight: 3.5,
    words: /\b(?:re-?sell|gift|transfer|donat|pass(?:ing)? on)\w*\b|\bgiv(?:e|es|ing) .{0,30}\bto (?:a |my |their |thier |some |another |other )?(?:friends?|someone|people|juniors?|roommate|students?|others?)\b|\bgiv(?:e|ing) (?:away|it to|them to)\b|\bleft ?over (?:days|credits?|balance|data|classes)\b|\bpass (?:it|them|my \w+) (?:on|to)\b/i, not: /\bmoney transfer\b/i, cards: [
    q("oldone", "How does the old one stop working once it's passed on?", "The seller still has a screenshot of it.", ["A new code is made, and the old one dies|A new code is made for the new person, and the old one stops working at that moment.|+code", "Names are checked|The name is checked when it's used.|+checkin"]),
    q("claim", "What if the other person never takes it?", "It was sent, and it just sits there.", ["It goes back after 7 days|If it isn't taken within 7 days, it goes back.", "It's lost|If it isn't taken, it's lost."]),
    q("wrong", "What if it goes to the wrong person?", "One wrong digit, or the link is forwarded.", ["It can be taken back until it's accepted|It can be taken back until the other person accepts it.", "Only a saved contact can get it|It can only go to someone they've saved."]),
    q("price", "Can they ask for more than they paid?", "Someone will buy twenty just to sell them on.", ["Never more than the first price|They can't ask for more than the first price.", "Any price, but only two each|They can ask any price, but pass on only two."], says(/sell|price/i)),
    q("same", "Does it stay exactly the same for the new person?", "It may have an end date, a cheap student price, or a form they never filled in.", ["Yes, with the same end date|It stays the same, with the same end date.", "It starts new for them|It starts new for them."]),
    q("off", "If the whole thing is called off, who gets the money?", "The first buyer paid you, and the second one paid the first.", ["Whoever has it now|Whoever has it now gets the money.", "Whoever paid us|Whoever paid us gets the money, and they sort it out."], (x) => x.money),
    q("undo", "Can it be taken back after that?", "They had a fight, and half of it is used.", ["No|Once it's accepted, it can't be taken back.", "What isn't used|What isn't used can be taken back."]),
  ] },
  { id: "access", name: "someone gets in, but only for a while", weight: 3.6,
    words: /\bonly works? (?:in|on|from|during|for|till|until)\b|\bworks? only (?:in|on|from|during|for|till|until)\b|\bthen (?:it )?(?:should |must |has to )?(?:stops?|ends?|expires?)\b|\b(?:guest|temporary|visitor|one[- ]?time) (?:pass|code|access|key|link|login|password)\w*\b|\bpre-?approv\w*\b|\bgive .{0,24}\b(?:access|code|key)\b|\bshare .{0,40}\bfor (?:a|an|one|two|\d+) (?:day|week|month|hour|sem\w*)s?\b|\b(?:revoke|remove) access\b/i, cards: [
    q("late", "What if they're a bit late, or need to come back in?", "She steps out at 11:55, and it stops working at 12.", ["It works a little longer|It works for 30 minutes longer.", "They ask, and someone says yes|They ask, and someone lets them in.|+approve"]),
    q("passed", "What stops them giving it to someone else?", "A code can be sent to anyone in a second.", ["It works for one person|It works for one person, and the name is checked.", "Everyone sees each time it's used|Each time it's used, the owner is told.|+alerts"]),
    q("now", "How quickly does it stop when you take it back?", "You took it back, but the other side is offline and still says yes.", ["Straight away, or it says it couldn't|It stops straight away. If that isn't possible, the owner is told.", "At the end of the day|It stops at the end of the day."]),
    q("copies", "What can they keep after it ends?", "They may have saved it, printed it or taken a photo.", ["Say that copies stay|The owner is told that saved copies stay.", "They can't save it|They can look, but not save or print it."], says(/share|page|file|photo|notes|diary|report|doc/i)),
    q("later", "Do they see changes made after it was shared?", "What you add tomorrow may not be meant for them.", ["No, only what was shared that day|They see it as it was that day.", "Yes, always the newest|They always see the newest."], says(/share|page|file|photo|notes|diary|report|doc/i)),
    q("used", "Is it good for one time, one day or every time?", "A guest from March can still walk in in June.", ["One time|It works once.", "Until the date they pick|It works until the date they pick."]),
    q("told", "Do they know that each use is recorded?", "It's their life too, not only your door.", ["Yes, and they can see it|They know it's recorded and can see it.", "Only the owner sees it|Only the owner sees it.|+records"]),
  ] },
  { id: "family", name: "several people use one account", weight: 3.4,
    words: /\bone (?:account|login|plan)\b|\bsame (?:account|login)\b|\bshar(?:e|ed|ing) (?:an? |one |my |the )?(?:account|login|password|plan|subscription)\b|\bfamily (?:plan|account|members?|sharing)\b|\b\d+ (?:family |people|members|friends|users)\b.{0,16}\b(?:use|share|on)\b/i, cards: [
    q("boss", "Who can add or remove people and see what's paid?", "Someone changes the password after a fight.", ["The one who pays|Only the person who pays can.|+members", "Everyone|Everyone in it can."]),
    q("private", "What can they not see of each other?", "History, messages, saved cards and health are not for the whole family.", ["Each has their own space|Each person has their own space the others can't open.|+hide", "They see everything|They all see everything."]),
    q("once", "What if they all use it at the same time?", "Four people, one screen that keeps signing out.", ["Up to the number who are in it|Everyone in it can use it at the same time.", "Two at a time|Two can use it at the same time."]),
    q("leaves", "What can someone take along when they leave?", "Someone moves out, or a couple breaks up.", ["Their own part|They take their own part to a new account.", "Nothing|Everything stays with the account."]),
    q("real", "How do we know they're really one family?", "Four strangers from the internet will split the price.", ["We don't check|We don't check for now.", "Same city, or a code each month|They confirm with a code each month.|+code"]),
    q("pays", "What happens to the others when the one who pays stops?", "They wake up locked out.", ["They have a week to take over|The others are told, and have a week to take over.|+alerts", "It ends for all|It ends for everyone."]),
  ] },
  { id: "machine", name: "a machine has to obey", weight: 3.6,
    words: /\b(?:switch|turn)(?:s|ed|ing)? (?:it |them |the \w+ |my \w+ )?(?:on|off)\b|\b(?:motors?|pumps?|door ?locks?|smart locks?|geysers?|sensors?|fridges?|meters?|chargers?|drones?|robots?|cctv|cameras?|thermostats?|sprinklers?|generators?|vending|kiosk|lifts?)\b|\btemp(?:erature)?s?\b|\biot\b|\b3d print\w*|\bwashing machines?\b/i, cards: [
    q("really", "How do they know it really happened?", "\"Sent\" isn't the same as \"it's on\".", ["It says \"asked\" until the machine answers|It says \"asked\" until the machine answers, then \"on\".|+status", "It says so only when it didn't work|They're told only when it didn't work.|+alerts"]),
    q("late", "What if there's no power or signal when they press it?", "It comes back three hours later. Should it still happen?", ["It's dropped after 5 minutes|If the machine can't be reached within 5 minutes, it's dropped and they're told.", "It happens when it's back|It happens as soon as the machine is back."]),
    q("silent", "What does it mean when the machine says nothing?", "Everything's fine, or it's dead.", ["No news is a warning|If nothing arrives for 15 minutes, that's a warning too.|+alerts", "It shows when it last spoke|It shows when it was last heard from."]),
    q("hand", "What if someone uses it by hand at the same time?", "Someone may be repairing it when it starts.", ["By hand always wins|Whoever is standing there always wins.", "The last one counts|The last one counts."]),
    q("stops", "What makes it stop by itself?", "The phone is dead and it keeps running.", ["After a time they set|It stops after a time they set.", "When something's wrong|It stops when something looks wrong."]),
    q("short", "How long must something be wrong before anyone is told?", "Every open door would ring the phone.", ["5 minutes|It has to be wrong for 5 minutes.", "Straight away|They're told straight away.|+alerts"], says(/alert|tell|warn|limit|above|below|notif|temp/i)),
    q("free", "What if it's still busy or broken when it's their turn?", "The one before them hasn't taken their things out.", ["They get the next free one|They get the next free one.", "The one before is reminded|The one before is reminded, and they wait.|+alerts"], says(/book|slot|charger|washing|print|reserve/i)),
  ] },
  { id: "goal", name: "it only happens if enough people join", weight: 3.5,
    words: /\bgoals?\b.{0,20}\b(?:reach\w*|met|not|isn'?t)\b|\bif enough\b|\benough people\b|\bminimum (?:of )?\d*\b|\bat ?least \d+ (?:people|students|orders|joins?|members)\b|\btarget\b.{0,16}\b(?:reach\w*|met|not)\b|\bcrowd ?fund\w*|\bmore (?:people|ppl) (?:buy|join|order)\w*\b|\bgroup (?:buy|order|discount|deal)\w*\b|\bchip(?:s|ping)? in\b/i, cards: [
    q("when", "Is the money taken straight away, or only when it's certain?", "Later, some cards won't work. Now, you have to give it all back.", ["Only when it's certain|Money is taken only when enough people have joined.", "Straight away, and given back|Money is taken straight away, and given back if it doesn't happen.|+refund"]),
    q("almost", "What if it's one short at the end?", "The one who started it will want to add it themselves.", ["Then it doesn't happen|If it's one short, it doesn't happen.", "They get one more day, once|It can be made one day longer, once."]),
    q("dropout", "What if someone drops out after it's certain?", "Now it's one short, and everything is ordered.", ["They still pay|After it's certain, dropping out still costs the same.", "The others decide|The others decide whether to go on.|+poll"]),
    q("fees", "Who pays the fee for giving money back?", "The payment company keeps its part each time.", ["We do|We pay it.|+money", "It's taken off, and we say so before|It's taken off, and they're told before they pay."]),
    q("bounce", "What if the money can't be given back?", "The card is closed, or the account is gone.", ["It waits, and they're asked where to|It waits, and they're asked where to send it.|+alerts", "They write to us|They write to us.|+admin"]),
    q("over", "What if more join than needed?", "Or the price keeps moving with each one.", ["It stops when it's full|It stops when it's full.", "Everyone can join until it ends|Everyone can join until it ends."]),
  ] },
  { id: "owed", name: "someone pays later, on trust", weight: 3.5,
    words: /\bon credit\b|\bkhata\b|\budh?aa?r\b|\b(?:at )?month[- ]?end\b|\bend of (?:the )?month\b|\bpay later\b|\bdues\b|\bowes?\b|\btab\b|\blen[dt]\w* money\b|\bborrow\w* money\b|\bunpaid\b|\binstal+ments?\b|\bemi\b/i, cards: [
    q("most", "How much can someone owe before it stops?", "₹200 is a snack. ₹6,000 is a fight.", ["₹1,000, then they pay first|Someone can owe ₹1,000. After that they have to pay first.", "The seller sets it for each person|The seller sets it for each person.|+admin"]),
    q("entry", "How do both agree on each entry?", "One says there were two, and the other remembers one.", ["Both see it straight away, and have a day to say no|Both see each entry straight away, and have one day to say it's wrong.|+alerts", "They confirm each one|The buyer confirms each entry.|+approve"]),
    q("part", "What about cash, or paying only a part?", "₹300 in hand, and nobody wrote it down.", ["The one who got it enters it|The person who got the money enters it.|+ledger", "Only payments in the app count|Only payments in the app count.|+money"]),
    q("gone", "What if they leave, or change their number, and still owe?", "Final year ends, and so does the phone number.", ["The name stays on the list|What they owe stays on their name.", "Someone vouches for them at the start|Someone else is named at the start and pays if they don't.|+approve"]),
    q("remind", "Who asks for the money?", "Nobody likes to, so nobody does.", ["The app, on the 1st|The app reminds them on the 1st.|+alerts", "The one who's owed|The person who's owed asks."]),
    q("late", "What happens when it's late?", "If nothing happens, the honest ones feel stupid.", ["They can't add more|They can't add more until it's paid.", "Nothing for now|Nothing happens for now."]),
  ] },
  { id: "later", name: "set now, happens later", weight: 3,
    words: /\bschedul\w+\b|\bat \d+ ?(?:am|pm|o'?clock)\b|\bwhen (?:nobody|no ?one) (?:is|will be)\b|\bgoes? live\b|\btonight\b|\bin advance\b|\bpre-?(?:order|book|plan)\w*\b|\bsend (?:it |them )?later\b|\bsend .{0,24}\bon (?:his|her|their|the)\b/i, cards: [
    q("changed", "What if something has changed by then?", "What was right on Monday is wrong on Friday.", ["It goes as it was set|It goes exactly as it was when it was set.", "It takes the newest|It uses whatever is newest at that moment."]),
    q("fails", "Who finds out if it doesn't work?", "It happens when nobody is looking. That was the idea.", ["The one who set it, straight away|The person who set it is told straight away.|+alerts", "It tries again, then tells them|It tries again twice, then tells them.|+alerts"]),
    q("back", "Until when can it be stopped?", "They remember at one minute to.", ["Until it starts|It can be stopped until it starts.", "Up to an hour before|It can be stopped until an hour before."]),
    q("owner", "What if the person who set it isn't there any more?", "They left, were removed, or are asleep.", ["It still happens|It still happens.", "Someone else can stop it|Someone else can see it and stop it.|+members"]),
    q("off", "What if the phone or server is off at that moment?", "At 3 am, that's not unusual.", ["It happens when it's back, within an hour|If it's back within an hour, it still happens. After that it's dropped.", "It's dropped, and they're told|It's dropped, and they're told.|+alerts"]),
    q("undo", "What if it goes wrong, does it go back by itself?", "There's nobody awake to decide.", ["No, it waits for someone|It stays as it is until someone looks.", "Yes, to how it was before|It goes back to how it was before.|+history"], says(/code|deploy|live|website|update|site/i)),
  ] },
  { id: "onesided", name: "one side keeps the record", weight: 3,
    words: /\bmarks? (?:who|when|attendance|present|absent|if)\b|\b(?:teacher|sir|warden|boss|owner|thekedar|contractor|manager|scorer|coach|umpire|uncle|staff|admin) (?:marks?|enters?|writes?|notes?|fills?|adds?|updates?)\b|\bkeeps? (?:the )?(?:score|record|count)\b|\bhow much (?:water|power|electricity|petrol|they|each)\b|\bfor (?:how much|what) (?:they|each|we)\b|\bovertime\b|\bper hour\b|\bwages?\b/i, cards: [
    q("see", "How does the other person see it and say it's wrong?", "They find out on payday, or in the exam hall.", ["They see it the same day, and can object for 2 days|They see it the same day, and have 2 days to say it's wrong.|+alerts", "Both confirm it on the spot|Both confirm it on the spot.|+approve"]),
    q("nophone", "What about someone without a smartphone?", "The person it matters to most may not have one.", ["An SMS|They get an SMS.|+alerts", "A list that's put up where all can see it|A list is put up where everyone can see it."]),
    q("half", "How is something in between counted?", "Half a day, an hour late, or a little extra.", ["Only full or half|Only full and half are counted.", "By the hour|It's counted by the hour."]),
    q("locked", "When can it no longer be changed?", "The money goes out tonight, and someone fixes it tomorrow.", ["At the end of the day|It's locked at the end of the day.", "When it's paid|It's locked when it's paid."]),
    q("measure", "How is it measured, and whose reading counts?", "With no meter, it's one person's word.", ["Everyone pays the same|Everyone pays the same, whatever they used.", "A photo of the reading|A photo of the reading is added.|+photos"], says(/how much|water|power|electric|petrol|use|meter/i)),
    q("fix", "Who can correct a mistake, and does it show?", "A quiet correction looks like cheating.", ["The one who made it, and it shows|The person who made it can correct it, and it shows.|+history", "A second person has to agree|A second person has to agree.|+approve"]),
    q("short", "Who's paid first if there isn't enough?", "The last three go home with nothing.", ["Everyone gets the same part|Everyone gets the same part of what's there.", "It doesn't start until there's enough|Nothing is paid until there's enough for all."], (x) => x.money),
  ] },
  { id: "silence", name: "no answer can mean two things", weight: 3.7,
    words: /\bif (?:she|he|they|someone|any ?one|nobody|no ?one|i|my \w+) (?:missed|misses|forg[eo]ts?|forgot|didn'?t|doesn'?t|hasn'?t|haven'?t|don'?t|is late|are late|not)\b|\bif .{0,14}\b(?:missed|not (?:done|taken|marked|reached|home|back))\b|\bdoes(?:n'?t| not) (?:come|return|reach|get) (?:back|home|there)\b|\breach\w* (?:home|safely)\b|\bnot (?:moved|opened|active) for\b/i, not: /\b(?:doesn'?t|don'?t|didn'?t|not) (?:come|reply|respond|accept|answer|show|turn up|pay|like|want)\b/i, cards: [
    q("means", "Does no answer mean it didn't happen, or that nobody pressed the button?", "Most of the time, they just forgot to press.", ["It says \"not marked\", never \"missed\"|It says \"not marked\", not \"missed\".", "It counts as missed after an hour|After an hour without an answer, it counts as missed."]),
    q("wait", "How long before someone else is told?", "Too early worries everyone for nothing.", ["30 minutes, after a second reminder|After a second reminder and 30 minutes, someone else is told.|+alerts", "Straight away|Someone else is told straight away.|+alerts"]),
    q("off", "What if their phone is off?", "It looks the same as something being wrong.", ["It says that the phone is off|It says that the phone can't be reached.|+status", "It counts as no answer|It counts as no answer."]),
    q("proof", "What proves that it was really done?", "They press yes so it stops ringing.", ["Their word|Their word is enough.", "A photo|They add a photo.|+photos"]),
    q("next", "Who's told if the first person doesn't react?", "They're in a meeting.", ["Nobody else|Nobody else is told.", "A second person after 15 minutes|After 15 minutes, a second person is told.|+alerts"]),
  ] },
  { id: "responders", name: "one need, and many who could answer", weight: 4.1,
    words: /\b(?:ping|ask|alert|notify|tell|message)\w* (?:all |every |any )?(?:the )?(?:near\w*|closest|available|free|everyone near|people near)\b|\bwho ?ever (?:accepts?|is (?:free|near|closest|available)|comes?|responds?|can)\b|\bany ?one (?:free|available|nearby|who can)\b|\bnearby (?:donors?|drivers?|helpers?|volunteers?|doctors?|people|students?)\b|\bvolunteers?\b/i, cards: [
    q("toomany", "What if more people say yes than are needed?", "Ten set off, and two were needed.", ["It closes when there are enough|It closes when enough have said yes, and the others are told.|+alerts", "A few extra, in case|Two more than needed are kept, in case someone drops out."]),
    q("quiet", "What if someone says yes and then goes quiet?", "Everyone else stopped looking.", ["The next one is asked after 10 minutes|After 10 minutes without a sign, the next one is asked.|+alerts", "The others stay on hold|The others are kept on hold until someone arrives."]),
    q("real", "How do we know the need is real?", "Hundreds of people get up for a joke.", ["One person checks it first|Someone checks it before it goes out.|+approve", "The person's number is confirmed|The person's number is confirmed first.|+code"]),
    q("fit", "Who shouldn't be asked at all?", "Someone who helped last week, or isn't able to.", ["People who said no or helped recently|People who helped recently or turned it off aren't asked.", "Everyone is asked|Everyone nearby is asked."]),
    q("far", "How far away is still useful, and does it grow?", "Nobody within 2 km. Then what?", ["2 km, then 5, then 10|It starts at 2 km and grows every 5 minutes.|+place", "The whole city|The whole city is asked."]),
    q("sees", "What do they see about the person who needs it?", "It's someone's name, place and problem on 200 phones.", ["The area and what's needed|They see the area and what's needed. The rest shows after they say yes.", "Everything|They see everything straight away."]),
  ] },
  { id: "truth", name: "people disagree about what's right", weight: 2.9,
    words: /\b(?:any ?one|everyone|all \w+|relatives|users|people) (?:can )?(?:adds?|fix\w*|edits?|corrects?)\b.{0,24}|\bwiki\b|\bfix (?:names?|dates?|details|info|mistakes?)\b|\bcrowd ?sourc\w*|\bfamily tree\b|\bcommunity (?:notes?|edits?|map)\b/i, cards: [
    q("differ", "What shows when two people say different things?", "Both are sure, and one of them is your aunt.", ["Both, with who said it|Both are shown, with who said it.", "The newest|The newest is shown."]),
    q("decides", "Who has the last word?", "Otherwise it's changed back every evening.", ["The person it's about, or who added it|The person it's about has the last word.", "One person who's in charge|One person has the last word.|+admin"]),
    q("double", "What if the same one is added twice?", "Two spellings, two entries, half of the details in each.", ["Someone joins them by hand|Someone can join two entries into one.", "The app points it out|The app says \"this may already be here\"."]),
    q("before", "Can they see what it was before?", "Someone will delete something that can't be found again.", ["Yes, and it can be brought back|Old versions can be seen and brought back.|+history", "Only who changed it last|It shows who changed it last."]),
    q("living", "What about details someone wants kept out?", "It's true, but it isn't theirs to tell.", ["The person can hide it|The person it's about can hide it.|+hide", "One private note to the person in charge|They can ask the person in charge to hide it.|+admin"]),
  ] },
  { id: "instep", name: "many phones have to be in step", weight: 3.6,
    words: /\b(?:in sync|sync(?:ed|hroni[sz]ed)?|same time|together|at once)\b.{0,40}\b(?:phones?|watch\w*|play\w*|listen\w*|music|video|movie|song)\b|\b(?:play|watch|listen|stream|start)\w*\b.{0,40}\b(?:in sync|same time|together|at once)\b|\bwatch part(?:y|ies)\b|\bmultiplayer\b|\bmetronome\b/i, cards: [
    q("delay", "What if one phone is slower or uses Bluetooth?", "Half a second is nothing, except in music.", ["Everyone waits for the slowest|It starts when the slowest phone is ready.", "Each can shift it a little|Each person can shift their own a little."]),
    q("drops", "What if someone drops out for a minute?", "A call comes in. Does everyone wait?", ["They come back to where the others are|They come back to where the others are now.", "It stops for everyone|It stops for everyone until they're back."]),
    q("controls", "Who can stop it, skip or change it?", "Two people press at the same time.", ["The one who started it|Only the person who started it can.", "Anyone, and it shows who|Anyone can, and it shows who did."]),
    q("late", "What about someone who joins late?", "They missed the first ten minutes.", ["They start where the others are|They start where the others are.", "They can catch up alone first|They can catch up alone first."]),
    q("leader", "What if the one who started it leaves?", "The others are still in the middle of it.", ["The next person takes over|The next person takes over.", "It ends|It ends for everyone."]),
    q("nonet", "Does it work without internet, phone to phone?", "The practice room is in the basement.", ["No, it needs internet|It needs internet.", "Yes, over the same Wi-Fi|It works over the same Wi-Fi."]),
  ] },
  { id: "noshow", name: "someone doesn't turn up", weight: 3.7,
    words: /\b(?:doesn'?t|does not|didn'?t|don'?t|won'?t|not) (?:come|show up|show|turn up|reach|arrive|pick ?up)\b|\bno[- ]?shows?\b|\bdont come\b/i, cards: [
    q("counts", "What counts as having come?", "A tap from the hostel bed isn't the same as standing there.", ["A code at the place|They scan a code at the place.|+code", "Someone there marks it|Someone there marks it.|+update"]),
    q("starts", "When does the time start?", "The one before them ran 15 minutes over.", ["When it's really free|It starts when it's really free.", "At the booked time|It starts at the booked time."]),
    q("just", "What if they walk in just after it was given away?", "They're standing there, and so is the other person.", ["It's gone, and they see why|It's gone, and they see why.", "They're next|They're next in line."]),
    q("next", "How long does the next person get to say yes?", "They're 20 minutes away and it's half over.", ["5 minutes, then the one after|They get 5 minutes, then the one after is asked.|+alerts", "Whoever is there can take it|Whoever is there can take it."]),
    q("again", "What if the same person does it every week?", "Without a rule, booking costs nothing.", ["After three times, a week's break|After three times, they can't book for a week.|+admin", "Nothing for now|Nothing happens for now."]),
    q("reason", "What if they had a good reason?", "The bus broke down.", ["They can say so before the time is up|They can say so before the time is up, and it doesn't count.", "It counts anyway|It counts anyway."]),
  ] },
  { id: "cutoff", name: "someone has already started preparing", weight: 3.3,
    words: /\bskip(?:s|ped|ping)? (?:a |the |my |one |some )?(?:meals?|lunch|dinner|breakfast|class|delivery|day|week|tiffin|milk)\b|\bcut from (?:the |my )?(?:mess|bill|fee)|\bcut (?:the |that )money\b|\bfinal count\b|\bhow many (?:people|ppl|guests) (?:are|r|will|they)\b|\bcater\w*\b|\bhead ?count\b|\brsvp\b|\bcustom (?:order|cake|made)\b/i, cards: [
    q("hours", "How long before does it have to be said?", "The vegetables are bought the evening before.", ["The evening before|It has to be said by 9 pm the evening before.", "3 hours before|It has to be said 3 hours before."]),
    q("full", "Does all of the money come back, or only a part?", "The cook is paid either way.", ["A fixed amount each time|A fixed amount comes back each time.", "All of it|All of it comes back."], (x) => x.money),
    q("still", "What if they said no and turn up anyway?", "Nobody at the counter knows.", ["The counter has a list|The person at the counter has a list.|+checkin", "They pay for one|They pay the full price for one.|+money"]),
    q("many", "How often can they do that?", "Before a long weekend, half of them will.", ["10 times a month|They can do it 10 times a month.", "As often as they like|They can do it as often as they like."]),
    q("silent", "How is someone counted who never answered?", "Is it zero, one or the whole family?", ["As coming|Someone who didn't answer is counted as coming.", "As not coming|Someone who didn't answer is counted as not coming."]),
    q("change", "What if it changes after the last moment?", "Two more cousins are in the car.", ["They're told it's too late|They see that it's too late.", "It's passed on, without a promise|It's passed on, without a promise.|+alerts"]),
  ] },
  { id: "aboutme", name: "you're in other people's things", weight: 3.6,
    words: /\b(?:remov|delet|eras)\w* .{0,30}\b(?:pics?|photos?|videos?|everything|data|posts?) .{0,16}\b(?:i am|i'm|they are|they're|they r|of me|about me|abt me|me)\b|\b(?:everything|data|all) (?:about|abt) (?:me|them|us)\b|\bdelet\w* (?:my |the |their )?account\b|\btagg?(?:ed|ing)?\b|\bpics? (?:they|i) (?:are|am|r) in\b/i, cards: [
    q("others", "What happens to things other people still use?", "A shared album, a group chat, or a review someone relied on.", ["It stays, without the name|It stays, but without their name.", "It goes too|It goes too, for everyone."]),
    q("agree", "Can they do it alone, or does someone have to agree?", "Eight people are in the photo, and one wants it gone.", ["Alone, for their own part|They can do it alone. For a group photo, they're blurred or cut out.", "The one who added it is asked|The person who added it is asked first.|+approve"]),
    q("wait", "Is there time to change their mind?", "It may be a bad evening, or someone else with their phone.", ["7 days|It really happens after 7 days, and they can stop it until then.", "No, straight away|It happens straight away."]),
    q("keep", "What has to be kept anyway, and are they told?", "Bills, refunds or a police case.", ["Payments, and we say so|Payment records are kept, and they're told which and how long.", "Nothing|Nothing is kept."]),
    q("copies", "What about copies people already saved?", "It's on eleven phones.", ["Say that copies stay|They're told that saved copies stay.", "The others are asked to delete theirs|The others are asked to delete theirs.|+alerts"]),
    q("real", "How do we know it's really them asking?", "It could be someone who wants a photo gone for another reason.", ["They sign in again|They sign in again first.|+code", "Someone checks|Someone checks it.|+admin"]),
    q("open", "What if they still have money, orders or a group they run?", "Gone, and three people are waiting.", ["That has to be finished first|They have to finish that first.", "It's handed to someone else|It's handed to someone else.|+members"], says(/account/i)),
  ] },
  { id: "contacts", name: "it uses details of people who never joined", weight: 3.6,
    words: /\bcontacts?\b(?! (?:us|support|admin|seller|the))|\bphone ?book\b|\baddress book\b|\bwhich (?:of my )?friends (?:already )?(?:use|have|are on)\b|\bfaces?\b|\binvite (?:my )?(?:all )?friends\b/i, cards: [
    q("leave", "Does the list leave the phone, and is it kept?", "It's 400 people who never said yes.", ["It's compared, then deleted|It's compared once, then deleted.", "It's kept to check again|It's kept, so new friends show up later."]),
    q("never", "What happens to people who aren't here?", "You now have their name and number.", ["Nothing is kept about them|Nothing is kept about them.", "They can be invited once|They can be invited once."]),
    q("found", "How can someone not be found this way?", "An ex, a teacher or a boss has their number too.", ["A switch, off at first|Being found by number is off until they turn it on.|+hide", "On, and they can turn it off|It's on, and they can turn it off.|+hide"]),
    q("told", "Is the other person told?", "\"Your boss just joined\" isn't always good news.", ["No|The other person isn't told.", "Only if both have each other|Only if both have each other's number."]),
    q("no", "What if they say no to sharing it?", "Many will.", ["They can search by name|They can still search by name.|+search", "A link they can send|They can send a link.|+invites"]),
  ] },
  { id: "languages", name: "the same thing in several versions", weight: 3,
    words: /\b(?:own|different|many|multiple|other|regional|local|two|both) languages?\b|\bin (?:hindi|tamil|telugu|marathi|bengali|kannada|punjabi|gujarati|hinglish|english)\b|\btranslat\w+|\bsubtitles?\b/i, cards: [
    q("checks", "Who checks that it still means the same?", "One wrong word can change the answer.", ["One person for each language|One person checks each language.|+approve", "Nobody, and it says so|Nobody checks it, and it says it was translated by a machine."]),
    q("wrong", "What if only one version is wrong?", "Some people had it harder than the others.", ["It's fixed for all, and the others stay|It's fixed, and whoever had the wrong one gets the benefit.", "It doesn't count for anyone|It doesn't count for anyone."]),
    q("original", "Can they see the original next to it?", "The technical word may only make sense in English.", ["Yes, with one tap|One tap shows the original.", "No|Only their own language is shown."]),
    q("typed", "What if people write their answer in another language or a mix?", "Most will type Hindi in English letters.", ["Anything is fine|Any language or mix is fine.", "Only the one they picked|Only the language they picked counts."]),
    q("changes", "When the original changes, what happens to the others?", "The English one was fixed, and the Tamil one is still old.", ["They say \"being updated\"|The others say that they're being updated.", "They change by themselves|They're translated again by themselves."]),
  ] },
  { id: "bid", name: "people bid against each other", weight: 3.9,
    words: /\bbid\w*\b|\bauction\w*/i, cards: [
    q("last", "What if someone bids in the last second?", "Everyone waits for the last second.", ["Whatever came before the end counts|Whatever came before the end counts.", "It goes on for 2 more minutes, up to an hour|A late bid adds 2 minutes, up to one hour in all."]),
    q("same", "What if two equal bids arrive together?", "One has fast internet, and one doesn't.", ["The one that reached us first|The one that reached us first counts.", "Both can bid once more|Both can bid once more."]),
    q("pays", "What if the winner doesn't pay?", "They got carried away.", ["The second one is asked|After a day, the second highest is asked.|+alerts", "It starts again|It starts again."]),
    q("fake", "What stops the seller's friends from pushing it up?", "Two accounts can double the price.", ["Names of bidders are shown|People can see who's bidding.", "Nothing for now|Nothing stops it yet."]),
    q("back", "Can a bid be taken back?", "₹5,000 instead of ₹500.", ["Within a minute|It can be taken back within a minute.", "No|It can't be taken back."]),
    q("low", "What if nobody bids enough?", "The seller won't give it away for ₹10.", ["A lowest price, set before|The seller sets a lowest price before.", "The highest bid wins, whatever it is|The highest bid wins, whatever it is."]),
  ] },
);

more("offline", [
  f("clockruns", "Does the clock keep running while they're offline?", "They lost four minutes, and so did their marks.", ["It stops, up to 10 minutes in all|The time stops while they're offline, up to 10 minutes in all.", "It keeps running|The time keeps running."], says(/test|exam|quiz|game|contest|round/i)),
  f("onpurpose", "How do we tell a real drop from someone switching it off?", "Two minutes offline is enough to ask a friend.", ["We don't, but it shows|We can't tell, but it shows how often it happened.|+records", "Only one drop is allowed|Only one drop is allowed."], says(/test|exam|quiz|attendance|contest/i)),
  f("notback", "What if the internet isn't back before it closes?", "Everything they did is on that phone.", ["What was saved counts|What was saved before it closed counts.", "They can send it within an hour|They can send it within an hour."], says(/test|exam|quiz|submit|deadline|attendance/i)),
  q("stale", "How do they know that what they see is old?", "It was right this morning.", ["It says when it was last updated|It says when it was last updated.", "Hidden after a day|It's hidden when it's older than a day."], (x) => !x.shared),
  q("onphone", "What private things stay on the phone?", "It gets lost, or lent to a cousin.", ["Only what they opened|Only what they opened is kept on the phone.", "Nothing private|Nothing private is kept on the phone."], (x) => !x.shared),
], /\b(?:internet|net|signal|network) goes\b/);
more("quiet", [
  q("running", "What about something that's still going on between them?", "An order, a payment, or work that's half done.", ["It can still be finished|What's already going on can still be finished.", "It ends|It ends straight away."], says(/block|order|sell|pay|work/i)),
  q("oldthings", "What happens to old messages, comments and tags?", "Their name is still under every photo.", ["They stay for both|They stay for both.", "They're hidden from both|They're hidden from both."], says(/block|hide|remove/i)),
  q("another", "What stops them coming in another way?", "A second account, a friend's phone, or a shared link.", ["The same number can't|The same phone number can't.", "We say that we can't stop it|They're told that this can't be stopped completely."], says(/block|hide|profile|see me/i)),
], /\bblock (?:someone|people|them|him|her|a |my |an )|\bcan'?t see me\b/);
more("newphone", [
  f("nocode", "What if the code never comes?", "They're abroad, or the network is down.", ["A call, or a code by email|After a minute, they can get a call or an email instead.", "They write to us|They write to us.|+admin"], says(/otp|code|login|log ?in/i)),
  q("enough", "What needs more than the code?", "Whoever has the SIM has everything.", ["Changing the number, and money|Changing the number or moving money needs a PIN too.|+code", "Nothing|The code is enough for everything."], says(/otp|code|login|log ?in/i)),
], /\botp\b|\blog ?in with\b|\bno password\b|\bwithout (?:a )?password\b/);
more("undo", [
  f("after", "Is everything that came after it worked out again?", "The strike, the total and the winner may all change.", ["Yes, and it shows what changed|Everything after it is worked out again, and it shows what changed.|+history", "No, only that one|Only that one is changed."], says(/score|ball|move|game|marks|entry|points|record|total|rating|rank|beat/i)),
  f("agree", "Does the other side have to agree?", "They've already planned around it.", ["Yes, within a minute|The other side has to agree within a minute.|+approve", "No, but it shows|They don't have to agree, but they see it."], says(/opponent|other|move|score|game|both|team/i)),
  q("times", "How often can they ask?", "It can be used just to annoy.", ["Twice|They can ask twice.", "Once in a while, not when there's a prize|They can ask, but not when there's something to win."], says(/opponent|game|move|ask|play/i)),
], /\btake back a? ?(?:move|turn)\b/);
more("reward", [
  f("earns", "What does the new person have to do before anyone gets it?", "Signing up is easy to fake.", ["Pay for something once|They have to pay for something once.", "Use it for a week|They have to use it for a week."], says(/refer|friend|invite|code|join/i)),
  f("protect", "Do they say it before, or can they claim it after?", "\"I was sick last Tuesday\" is easy to say.", ["Before the day is over|They have to say it before the day is over.", "Up to 2 days after|They can say it up to 2 days after."], says(/streak/i)),
  q("holds", "Does a protected day count, or is it only skipped?", "Friends compare the number.", ["It's skipped, the number stays|The number stays as it is.", "It counts|It counts as a day."], says(/streak/i)),
  q("cap", "What's the most one person can get, and in all?", "Someone will post the code to 5,000 people.", ["10 friends each, and a fixed total|Each person can get it for 10 friends, and there's a fixed total.", "No limit|There's no limit."], says(/refer|friend|invite|code|join|₹|rs/i)),
], /\b(?:give|get) (?:₹|rs\.? ?)?\d+ ?(?:rs|rupees|₹)? to both\b|\bjoins? with my code\b/);
more("vote", [
  q("secret", "Can anyone find out who voted for what, even you?", "If the admin can, people will vote carefully.", ["No, not even us|Nobody can find out, not even us.", "Only if there's a complaint|One person can look if there's a complaint.|+admin"], says(/election|secret|anonym|president|cr\b|college/i)),
  q("withdraws", "What if a choice is taken away while people are voting?", "Half have already picked it.", ["Those people can vote again|People who picked it can vote again.|+alerts", "Those votes are lost|Those votes don't count."]),
]);
more("price", [
  f("down", "Does it go down again, and what about those who paid more?", "Two people cancel, and the next one pays less.", ["It never goes down|It never goes down.", "It goes down, and nobody gets money back|It can go down, and nobody gets money back."], says(/goes? up|increas|rise|drop|surge|more (?:people|ppl)/i)),
  q("stops", "What's the highest it can go?", "Without an end, it'll be in someone's screenshot.", ["Double the first price|It stops at double the first price.", "No limit|There's no limit."], says(/goes? up|increas|rise|surge|more (?:people|ppl)/i)),
  q("push", "What stops one person pushing it?", "Ten orders, all cancelled later.", ["Only paid ones count|Only paid orders count.", "Nothing for now|Nothing stops it yet."], says(/goes? up|increas|rise|surge|more (?:people|ppl)|drop/i)),
]);
more("moneyback", [
  f("used", "After which point is something already used up?", "The food is cooked, the seat was kept, or the file is downloaded.", ["Once someone starts on it|Once someone starts on it, nothing comes back.", "A day before|Until a day before, all of it comes back."]),
  f("loss", "Who takes the loss after that?", "Somebody worked for it.", ["The one who cancels|The person who cancels takes the loss.", "The app|We take the loss.|+money"]),
  q("habit", "What about people who use it and always cancel after?", "\"Any time\" is an invitation.", ["Three times, then no more|After three times, no money comes back.|+admin", "Nothing for now|Nothing happens for now."]),
  q("coupon", "What comes back if part was paid with points or a coupon?", "They'd get money they never paid.", ["Only what they really paid|They get back only what they really paid.", "The points too|They get the points back too."]),
]);
more("personal", [
  q("lock", "What does the alert on the lock screen say?", "Their family may read it.", ["Only that there's something new|It only says that there's something new.", "Everything|It says everything."]),
  q("stop", "Can they stop it without the other person noticing?", "Turning it off can start a fight.", ["Yes, it just looks old|The other person sees the last one, without a message.", "The other person is told|The other person is told.|+alerts"], says(/share|bf|gf|partner|friend|location|with my/i)),
  q("part", "Which parts are shared, and which never?", "The dates are one thing, and the notes are another.", ["They pick each part|They pick each part they share.|+hide", "All of it|All of it is shared."], says(/share/i)),
], /\bcycle\b|\bshare my \w+ .{0,16}with (?:my )?(?:bf|gf|boyfriend|girlfriend|partner|husband|wife|therapist|friend)\b/);
more("behalf", [
  f("change", "Who can change or cancel it when they don't agree?", "One booked it, and the other has to go.", ["Both can|Both can change or cancel it.", "The one who did it|Only the person who did it can."]),
  q("sees", "What can the one who did it see afterwards?", "The report, the bill or where they are.", ["Only that it's done|They see only that it's done.", "Everything|They see everything."]),
], /\bfor (?:their|thier|his|her) (?:son|daughter|mom|dad|parents?)\b/);
more("approval", [
  q("good", "How long is a yes good for?", "One time, one day or always?", ["One time|It's good for one time.", "Until they take it back|It's good until it's taken back."], says(/guest|entry|pre|allow|enter|gate/i)),
  q("cannotload", "What if the list can't be opened at that moment?", "The person is standing there, and the phone has no signal.", ["They call|They call the person.", "The last list is kept on the phone|The last list is kept on the phone.|+records"], says(/guest|gate|guard|entry|door/i)),
], /\bif .{0,14}\bsays? (?:ok|yes)\b/);
more("scarce", [
  f("money", "Do they have to pay something to hold it?", "Saying \"I'll come\" costs nothing.", ["No, just their name|They don't pay anything to hold it.", "A small amount, which they lose if they don't come|They pay a small amount, and lose it if they don't come.|+money"], says(/\bhold\b|\breserve\b|\bkeep\b|\bbook\b/i)),
  f("auto", "Is the next person added straight away, or asked first?", "They may have made other plans.", ["Asked, with 30 minutes to say yes|They're asked, and have 30 minutes to say yes.|+alerts", "Added straight away, and told|They're added straight away, and told.|+alerts"], says(/wait|full|opens?|free/i)),
  q("close", "How close to the start can a place still be given?", "At 6 am, for something at 7?", ["Up to 3 hours before|A place can be given until 3 hours before.", "Until it starts|A place can be given until it starts."], says(/wait|full|opens?|free/i)),
  q("three", "What if three friends are next, and there's one place?", "They won't come alone.", ["It goes to the next single person|It goes to the next person who needs one.", "They can take one or pass|They can take the one, or pass."], says(/wait|full|list/i)),
  q("others", "What do others see while it's held?", "If it just disappears, they stop looking.", ["\"On hold\", and until when|It says \"on hold\", and until when.", "It isn't shown|It isn't shown."], says(/\bhold\b|\bkeep\b|\breserve\b/i)),
  q("rules", "Is the app allowed to do this for them?", "Some sites block accounts that book by machine.", ["No, we only open the page in time|We only open the page in time, and they press the button.", "Yes, where it's allowed|It books by itself where that's allowed."], says(/tatkal|auto|bot/i)),
  q("twice", "What if money goes out but nothing was booked?", "And it tries again, and pays twice.", ["It never tries again before the money is back|It never tries again until that's cleared.|+status", "It tries again|It tries again straight away."], says(/tatkal|auto|pay/i)),
], /\bhold .{0,24}\bfor me\b|\bif (?:its|it's) full\b|\bspot opens?\b|\bso (?:nobody|no ?one) takes?\b/);
more("repeats", [
  f("one", "If they move one, do all the coming ones move too?", "This Friday only, or every Friday from now on?", ["Only that one|Only that one changes.", "They're asked each time|They're asked: only this one, or all from now on."], says(/book|slot|class|meet|week|session/i)),
  f("some", "What if some of the dates are already taken?", "Eleven weeks are free, and two aren't.", ["The free ones are booked, and it says which aren't|The free ones are booked, and it says which ones aren't.", "All or nothing|It's booked only if all are free."], says(/book|slot|class|court|room/i)),
  q("payeach", "Is it paid each time or all at once?", "What comes back if they stop halfway?", ["Each time|It's paid each time.|+money", "All at once, and the rest comes back|It's paid at once, and what's left comes back.|+money"], (x) => /book|class|slot|session/i.test(x.t)),
]);
more("changed", [
  f("note", "Which changes need a note that everyone sees?", "A spelling mistake is one thing, a wrong name is another.", ["All of them|Every change shows that it was changed.", "Only what changes the meaning|Only changes to the meaning show a note."], says(/post|article|news|message|notice|publish|menu/i)),
  q("links", "What about alerts and shared links with the old one?", "The wrong headline is still in their chats.", ["The link opens the new one|The link opens the new one, and says it was changed.", "A second alert|A second alert is sent.|+alerts"], says(/post|article|news|notice|publish|announce/i)),
]);
more("rating", [
  q("does", "What does a low one really do?", "Someone may lose their income over it.", ["Nothing, it's only shown|It's only shown.", "Someone looks at it below 3|Below 3, someone looks at it.|+admin"]),
  q("countsas", "Can they rate something that was cancelled?", "It never happened, but they're angry.", ["No|Only what really happened can be rated.", "Yes, but it says so|They can, and it says that it was cancelled."]),
]);
more("proof", [
  f("until", "How long is it good for?", "They graduate in May and still pay half in August.", ["Until the date on it|It's good until the date on it, then they're asked again.|+alerts", "One year|It's good for one year."], says(/student|college id|id card|licen|certificate|member/i)),
  f("nocan", "What if their phone is dead or has no camera or signal?", "They're sitting right there.", ["Someone marks them by hand|Someone can mark them by hand.|+admin", "They're out of luck|It doesn't count without it."], says(/scan|qr|attendance|check.?in/i)),
  q("latecount", "What about someone who does it 20 minutes late?", "Present, late or absent?", ["Late, after 10 minutes|After 10 minutes it counts as late.", "Not at all|After 10 minutes it doesn't count."], says(/attendance|check.?in|class/i)),
], /\bcollege id\b|\bstudent discount\b/);
more("guess", [
  q("check", "Who has to look at it before it's used?", "It'll be read by someone who trusts it.", ["They check it first|They check it before it's used.", "Nobody|It's used as it is."], says(/photo|pic|scan|prescription|bill|receipt|list/i)),
  q("twonames", "What if the same thing shows up under two names?", "It looks like two, and it's one.", ["They can join them|They can join the two.", "The app points it out|The app asks if they're the same."], says(/list|medicine|item|contact|bill/i)),
  q("inside", "How does it know it's really in the right place?", "A bike next to the bus looks the same.", ["Three phones have to agree|It counts only when three phones agree.", "They say so|They say so with one tap."], says(/location|bus|phones?|gps/i)),
], /\btake (?:a )?(?:pics?|photos?) of\b/);
more("number", [
  q("two", "Which one counts when two say different things?", "Two phones, two places.", ["The newest|The newest counts.", "The one most agree on|What most of them say counts."], says(/phones?|location|students|people|live/i)),
  q("nobody", "What shows when nobody has said anything?", "Empty looks like zero.", ["\"Not known\"|It says \"not known\".", "The last one, and when|It shows the last one, and when that was."]),
]);
more("splitcost", [
  f("different", "What if people use different amounts of it?", "One gets out halfway, and one brought two bags.", ["Everyone pays the same|Everyone pays the same.", "By how much each one used|Each pays for what they used."], says(/ride|auto|cab|fare|water|power|trip|tanker|petrol/i)),
  f("whopays", "Who pays first, and how do they get it back?", "Someone gets out, says bye, and never pays.", ["One pays, and the others pay them in the app|One person pays, and the others pay them back in the app.|+money", "Everyone pays before it starts|Everyone pays before it starts.|+money"], says(/ride|auto|cab|fare|tanker|order|trip/i)),
], /\bshare one\b|\bsplit\b/);
more("sos", [
  f("carries", "What actually carries it when there's no network?", "Without any signal, no app can send anything.", ["SMS, and it says when even that fails|It tries an SMS, and says clearly when nothing went through.", "Another device nearby|It goes through another device nearby, like a radio."], says(/sea|offline|network|signal|mountain|trek|boat/i)),
  q("received", "How do they know that someone got it?", "Pressing a button and hearing nothing is the worst part.", ["It says who saw it, and when|It says who saw it, and when.|+status", "Someone calls them|Someone calls them back."]),
  q("whichplace", "Which place is sent if the last one is old?", "They've moved since then.", ["The last one, with its time|The last place is sent, with its time.|+place", "It keeps sending new ones|It keeps sending the newest place.|+place"]),
], /\burgent\w*\b/);
more("together", [
  q("twice", "What if two people do it at the same moment without knowing?", "Both fed the dog, or both bought the milk.", ["It shows when someone has started|It shows as soon as someone has started.|+status", "The second one is told|The second one is told that it was already done.|+alerts"], says(/mark|feed|fed|buy|bought|does|done|chore|double/i)),
  q("notmarked", "What shows when nobody has marked it?", "\"Not done\" and \"nobody pressed\" aren't the same.", ["\"Nobody has marked it\"|It says that nobody has marked it.", "\"Not done\"|It says that it isn't done."], says(/mark|fed|done|tick/i)),
  q("window", "When does the next one start?", "Is a late lunch at 5 still lunch?", ["At fixed times|It starts again at fixed times.", "A few hours after the last|It starts again a few hours after the last one."], says(/feed|fed|meal|dinner|daily|dose/i)),
], /\bfamily marks\b|\bso (?:he|she|it|they) do(?:esn'?t|n'?t|esnt|nt) get double\b|\bdouble\b/);
more("outsider", [
  q("claims", "What if they never open it?", "It was meant for them, and it just sits there.", ["It ends after 7 days, and the sender is told|After 7 days it ends, and the sender is told.|+alerts", "One reminder|They get one reminder.|+alerts"], says(/gift|invite|send|share/i)),
], /\b(?:isn'?t|isnt|not|arent|aren'?t) on (?:the |this |our )?app\b/);
more("child", [
  f("saysyes", "How does the person say yes before it starts?", "It's about them, and they may not know.", ["They get a code and confirm|They get a code and confirm it themselves.|+code", "The parent says they agreed|The parent says that they agreed."], says(/son|daughter|profile/i)),
  q("wins", "Whose word counts when they don't agree?", "One wants it gone, and the other wants it up.", ["The person it's about|The person it's about decides.", "The parent, until they're 18|The parent decides until they're 18."]),
  q("starts", "When does the extra time start?", "Mummy said yes at 5, and the phone was picked up at 7.", ["From the yes|It starts from the yes.", "When it's used|It starts when it's used."], says(/min|hour|time/i)),
  q("asks", "How often can they ask?", "Twenty requests in one meeting.", ["Three times a day|They can ask three times a day.", "As often as they like|They can ask as often as they like."], says(/ask|request/i)),
]);
TWISTS.find((w) => w.id === "price").words = new RegExp(TWISTS.find((w) => w.id === "price").words.source.replace("|\\bbid\\w*\\b|\\bauction\\w*", "") + "|\\bprice goes\\b", "i");

// The long tail: situations that come up less often, and still decide everything when they do.
TWISTS.push(
  { id: "twicesent", name: "it may be sent twice", weight: 3.8,
    words: /\b(?:twice|two times|2 times|double)\b.{0,20}\b(?:pay\w*|paid|charg\w+|cut|order\w*|sent|book\w*|submit\w*|press\w*|click\w*|tap\w*)\b|\b(?:pay\w*|paid|charg\w+|cut|order\w*|press\w*|click\w*|tap\w*|submit\w*|money)\b.{0,30}\b(?:twice|two times|2 times|double)\b|\bdouble (?:charge|payment|tap|click|order)\w*\b/i, cards: [
    q("same", "How do we know the second one wasn't meant?", "Sometimes people really do want two.", ["The same thing within a minute counts once|The same thing within a minute counts once.", "The app asks: \"again?\"|If it's the same as a minute ago, the app asks if they want another."]),
    q("waiting", "What do they see while it's still going through?", "A button that does nothing gets pressed again.", ["The button turns off and says \"sending\"|The button turns off and says \"sending\".|+status", "They can go on, and it shows at the top|They can go on, and it shows at the top."]),
    q("unknown", "What if the money is gone, but we never heard back?", "The bank says yes, and the internet dropped before we got it.", ["\"Checking\", and we ask the bank|It says \"checking\" until the bank answers.|+status", "It counts as not paid, and comes back|It counts as not paid, and the money comes back."], (x) => x.money),
    q("already", "What if both went through before anyone noticed?", "Two parcels are on their way.", ["The second one is undone by itself|The second one is undone by itself, and they're told.|+alerts", "They ask us|They ask us, and we fix it.|+admin"]),
    q("otherphone", "What if it's done from two phones or by two people?", "Both roommates paid the same bill.", ["The second one is told it's done|The second one is told that it's already done.", "Both count|Both count, and one can be taken back."]),
  ] },
  { id: "rates", name: "a rate that keeps moving", weight: 3.3,
    words: /\b(?:currenc\w+|exchange rate|dollars?|euros?|pounds?|baht|dirhams?|yen|forex)\b|\brates\b(?! (?:the|each|my|him|her|them|it|a |our|your))|\b(?:gst|tax|interest|exchange|market|current|daily|latest|today'?s?)(?: \w+)? rate\b|\btodays? (?:price|rate)s?\b|\bconver(?:t|ts|sion)\b.{0,20}\b(?:rupees?|dollars?|units?|kg|money)\b|\bper (?:minute|km|unit|litre|kg)\b|\b(?:units?|mg|kgs?|litres?|km|miles) (?:and|or|to|vs)\b|\bmarket price\b|\bgold\b/i, cards: [
    q("moment", "The rate of which moment counts?", "The day they paid, the day they look, or the day they settle?", ["The day it happened|The rate of the day it happened counts, and stays.", "Today's|Today's rate counts, so the number moves."]),
    q("from", "Where does it come from, and what if that stops?", "The website you copy it from is down on a Sunday.", ["One named source, shown next to it|It comes from one source, which is shown next to it.", "Someone enters it each day|Someone enters it each day.|+update"]),
    q("old", "How do people see that it's old?", "A number from Friday looks exactly like one from today.", ["The date and time next to it|The date and time are shown next to it.", "It turns grey after a day|After a day, it turns grey."]),
    q("acted", "What if someone acted on it and it was wrong?", "They drove 40 km because of that price.", ["We say it's only a guide|It says that it's only a guide.", "They can report it|They can report it, and it's checked.|+report"]),
    q("units", "What if the numbers come in different units?", "One is in mg, and the other in mmol.", ["Each one is changed to one unit|Everything is changed to one unit, and the original is kept.", "They pick the unit each time|They pick the unit each time."], (x) => /unit|kg|mg|litre|machine|km|miles|convert/i.test(x.t)),
    q("round", "How is it rounded, and who gets the difference?", "Over a whole trip, it adds up.", ["To the nearest rupee|It's rounded to the nearest rupee.", "Two decimals, shown as they are|It's shown with two decimals."]),
  ] },
  { id: "newrules", name: "new rules for people who already joined", weight: 3.7,
    words: /\bnew (?:prices?|rules?|rates?|policy|plans?|terms|syllabus|timings?|fees?)\b|\b(?:old|existing|current|earlier) (?:users?|customers?|members?|people|students?|sellers?)\b|\bfrom (?:the )?(?:1st|next month|next week|tomorrow|january|april|june|next sem\w*)\b|\b(?:govt|government|college|rbi)\b.{0,16}\bchang\w+|\bgst\b|\bkeep(?:s)? (?:paying )?(?:the )?old\b/i, cards: [
    q("who", "Who counts as an old one?", "Someone who joined yesterday, or who never paid?", ["Whoever had paid before that day|Whoever had paid before that day counts as old.", "Whoever had an account|Whoever had an account before that day counts as old."]),
    q("long", "How long do the old rules last for them?", "\"Forever\" is easy to say and hard to keep.", ["One year, and they're told|The old rules last one year, and they're told.|+alerts", "As long as they stay|The old rules last as long as they don't stop."]),
    q("back", "What if they stop and come back, or change something?", "They missed one payment. Is the old price gone?", ["A month to come back|If they come back within a month, nothing changes.", "Then the new rules count|Once they stop or change it, the new rules count."]),
    q("made", "What happens to things that already exist?", "Old bills must still show the old rate.", ["They stay as they were|What already exists stays as it was.", "They're changed too|They're changed too, and it shows.|+history"]),
    q("day", "Which moment decides, for something that started before and ends after?", "Ordered on the 31st, delivered on the 2nd.", ["When it was started|What counts is when it was started.", "When it's finished|What counts is when it's finished."]),
    q("tell", "When and how are they told?", "They'll find out from a screenshot in a group.", ["30 days before, in the app and by email|They're told 30 days before.|+alerts", "The day it changes|They're told on the day.|+alerts"]),
  ] },
  { id: "runsout", name: "it runs out while it's being used", weight: 3.6,
    words: /\b(?:gets?|is|becomes?|goes|went) (?:empty|over|finished|zero|low)\b|\bruns? (?:out|low)\b|\b(?:balance|wallet|recharge|pack|data|credits?|minutes|battery|fuel)\b.{0,16}\b(?:empty|over|finish\w*|zero|low|ends?|runs?)\b|\bprepaid\b|\bper minute\b/i, cards: [
    q("warn", "When are they warned?", "In the middle of a sentence is too late.", ["Two minutes before|They're told two minutes before.|+alerts", "At the start, how long it will last|At the start, they see how long it will last."]),
    q("middle", "Does it stop at once, or can they finish?", "The most important part is always at the end.", ["One more minute, then it stops|They get one more minute, then it stops.", "They finish, and owe the rest|They can finish, and owe the rest."]),
    q("more", "Can they add more without stopping?", "They have the money, and it still cut them off.", ["Yes, from the same screen|They can add more from the same screen.|+money", "They have to start again|They have to add more and start again."]),
    q("part", "How is a part counted?", "Ten seconds of a minute.", ["A started one counts in full|A started one counts in full.", "By the second|It's counted by the second."]),
    q("other", "What about the person on the other side?", "They were working, and it went dark.", ["They're told why it ended|They're told why it ended.", "They still get paid for the time|They get paid for the time that was used.|+money"]),
    q("broke", "What if it stopped because of the network, not the money?", "They'll say it cost them twice.", ["They can go on within 5 minutes|They can go on within 5 minutes for free.", "Nothing for now|Nothing happens for now."]),
  ] },
  { id: "allowed", name: "only some people are allowed", weight: 3,
    words: /\b\d\d ?\+|\babove \d\d\b|\bunder \d\d\b|\bage\b|\badults? only\b|\b(?:girls?|women|ladies|boys|men|students?|members?|alumni|seniors?|freshers?|toppers?|locals?|residents?|verified \w+)[- ]only\b|\bonly (?:for |to |show |by |let )?(?:the )?(?:girls?|women|ladies|boys|men|students?|members?|alumni|seniors?|freshers?|toppers?|residents?|verified|those|people who|ppl who|users)\b|\beligib\w+|\bqualif\w+|\bthat i can (?:actually )?(?:get|apply)\b|\bfrom (?:my|our|the same) (?:college|year|branch|city|hostel)\b/i, cards: [
    q("know", "How do we know that someone is allowed?", "Everybody will tick the box.", ["They say so|They tick a box.", "Something we can check|It's checked with something they can't easily change.|+admin"]),
    q("wrongno", "What if it keeps out someone who should be allowed?", "Their document has another name or an old photo.", ["They can write to us|They can ask, and someone looks at it.|+admin", "They can try another way|They can prove it in another way."]),
    q("lie", "What happens when someone lies to get in?", "One is enough to make the others leave.", ["They're removed|They're removed.|+admin", "The others can report them|The others can report them.|+report"]),
    q("later", "What if it's no longer true for someone?", "They turn 18, graduate or move away.", ["It's checked once a year|It's checked once a year.|+alerts", "Once in, they stay|Once they're in, they stay."]),
    q("see", "What do people see who aren't allowed?", "\"Not found\" confuses them, and \"not for you\" stings.", ["That it exists, and who it's for|They see that it exists, and who it's for.", "Nothing|They don't see it at all."]),
    q("missing", "What if we don't have the information to decide?", "They left that field empty, so they miss the best one.", ["It's shown, with \"check this yourself\"|It's shown, with \"check this yourself\".", "They're asked for it|They're asked for that one detail."]),
  ] },
  { id: "overstay", name: "someone stays longer than agreed", weight: 3.3,
    words: /\brent(?:s|ed|ing)? out\b|\bpark(?:ing)? (?:spot|slot|space|place)\b|\bparking\b|\bper hour\b|\bhourly\b|\bwhile (?:i'?m|i am|we are|we'?re|im) (?:at|away|out|not)\b|\bfor (?:a few|some|two|2|3|\d+) hours?\b|\breturn(?:s|ed)? (?:it )?(?:by|before|on time)\b|\bover ?stay\w*\b|\bco-?working\b/i, cards: [
    q("still", "What if they're still there when the time is over?", "The next person, or the owner, is standing outside.", ["15 minutes are free, then it costs double|15 minutes are free. After that it costs double.|+money", "They're called|They get a message, then a call.|+alerts"]),
    q("next", "What does the next person get?", "They've paid too, and it's taken.", ["Their money back and another place|They get their money back, or another place.|+refund", "15 minutes are kept free between two|15 minutes are kept free between two people."]),
    q("early", "What if they leave early?", "They paid for four hours and stayed for two.", ["Nothing comes back|Nothing comes back.", "The rest comes back if someone else takes it|The rest comes back if someone else takes it."]),
    q("owner", "What if the owner needs it back suddenly?", "They came home sick at 2 pm.", ["They have to wait|They have to wait until it's over.", "They can, and pay for it|They can end it, and the other person gets everything back.|+refund"]),
    q("damage", "What if something is broken afterwards?", "Both say it was like that before.", ["A photo before and after|A photo is taken before and after.|+photos", "They sort it out|They sort it out with each other."]),
    q("really", "Who says when they came and when they left?", "Neither wants to be the one who pays more.", ["They tap when they come and go|They tap when they come and when they go.|+checkin", "The booked time counts|The booked time counts."]),
  ] },
  { id: "sources", name: "one number from several places", weight: 3.3,
    words: /\bfrom (?:both|all|any (?:machine|device|app|bank|phone)|different|multiple|many|several)\b|\bin one (?:graph|place|list|screen|app|page|calendar)\b|\ball (?:my |of my )?\w+ in one\b|\bwatch and\b|\btotal .{0,20}\bfrom\b|\bcombin\w+ .{0,20}\bfrom\b|\bboth (?:my )?(?:apps|devices|watch|banks?|accounts?)\b/i, cards: [
    q("twice", "How do we know it isn't the same thing counted twice?", "The watch and the phone both saw the same walk.", ["At the same time, only one counts|When both have the same minute, only one of them counts.", "They choose one for each day|They choose which one counts for each day."]),
    q("differ", "Which one is right when they don't agree?", "One says 8,000, and the other 11,000.", ["The one they trust most, picked once|They pick once which one they trust most.", "Both are shown|Both are shown next to each other."]),
    q("units", "What if they use different units or times?", "One counts from midnight, and the other from when you wake up.", ["Everything is changed to one|Everything is changed to one unit and one time.", "Each keeps its own, and it says so|Each keeps its own, and it says so."]),
    q("gap", "What shows when one of them stops sending?", "The total drops, and they think they got worse.", ["\"Missing since Tuesday\"|It says since when one is missing.", "The total of what's there|It shows the total of what's there."]),
    q("remove", "What happens to the old numbers when one is taken away?", "They sell the watch, and a year of runs came from it.", ["They stay|They stay.", "They're asked|They're asked if they should stay."]),
  ] },
  { id: "rename", name: "a name or link that others already use", weight: 3.2,
    words: /\buser ?names?\b|\bchang\w+ (?:my |their |the |his |her )?(?:name|id|link|url|handle)\b|\b(?:one|same|single|permanent) link\b|\blink that (?:always|never)\b|\brenam\w+|\bshort link\b/i, cards: [
    q("old", "What happens to links and mentions with the old one?", "It's printed on a card, or in forty chats.", ["They still work for a year|Old links still work for a year.", "They stop, and say so|They stop working, and say that it was changed."]),
    q("taken", "Can someone else take the old one?", "Then they get that person's messages, and look like them.", ["No, never|Nobody else can take the old one.", "After 6 months|After 6 months, someone else can take it."]),
    q("often", "How often can it be changed?", "Some people change it to avoid being found.", ["Once a month|It can be changed once a month.", "Any time|It can be changed at any time."]),
    q("before", "Do others see what it was before?", "Friends are confused, and someone who was hurt needs to know.", ["For 30 days|The old one is shown for 30 days.", "No|The old one isn't shown."]),
    q("like", "What if it looks like somebody else's?", "One letter less, and people send them money.", ["Names that look the same aren't allowed|Names that look like another one aren't allowed.", "People can report it|People can report it.|+report"]),
    q("newest", "Do people who opened it before now see something else?", "They judged the old one, and it now says something different.", ["Always the newest, with the date|It always shows the newest, with the date.", "What they saw then|They see what was there when they first opened it.|+history"]),
  ] },
  { id: "worry", name: "someone may not be okay", weight: 4,
    words: /\b(?:suicid\w*|self[- ]?harm\w*|depress\w+|really dark|dark thoughts?|mental health|anxiety|panic attack|crying|lonely)\b|\bmood\b/i, cards: [
    q("knows", "Does the person know beforehand that someone may be told?", "If they find out later, they'll never write honestly again.", ["Yes, they choose who, at the start|They choose at the start who's told, or nobody.|+hide", "It's in the rules|It's explained in the rules."]),
    q("wrong", "What if it was only a song or a bad joke?", "One false alarm can break their trust.", ["The person is asked first|The person is asked first, and nobody else is told yet.", "Someone looks before anyone is told|A trained person looks before anyone is told.|+admin"]),
    q("does", "What is the friend supposed to do?", "They're scared too, and it's 2 am.", ["Clear steps, and a helpline number|They get clear steps and a helpline number.", "Only that they should call|They're only asked to call."]),
    q("now", "What do they see at that moment?", "It matters more than who gets told.", ["A helpline and a way to talk to someone|They see a helpline and a way to talk to someone.", "The person they chose|They can reach the person they chose with one tap."]),
    q("nobody", "What if the friend doesn't see it?", "Now it looks as if someone knows, and nobody does.", ["It says that nobody has seen it|The person sees that nobody has seen it yet, and the helpline stays there.", "A second person is told|A second person is told.|+alerts"]),
    q("expert", "Who with experience has checked this?", "Good intentions can make it worse.", ["A counsellor looks at it before launch|A counsellor looks at it before it goes live."]),
  ] },
  { id: "legacy", name: "after someone can't do it themselves", weight: 3.8,
    words: /\bif something happens to (?:me|him|her|them)\b|\bafter (?:my |his |her |their )?death\b|\bnominee\b|\binherit\w*|\bwhen i'?m gone\b|\bin (?:a )?coma\b/i, cards: [
    q("says", "Who says that it happened, and how is it checked?", "An angry brother could say so too.", ["A document, checked by a person|A document is needed, and a person checks it.|+admin", "Nobody opened it for 6 months|It counts when nobody has opened it for 6 months."]),
    q("wait", "Is there time for the person to say \"I'm still here\"?", "They were travelling without a phone.", ["30 days, with messages to every address|For 30 days, they're asked in every way we have.|+alerts", "No|There's no waiting time."]),
    q("not", "What should never be passed on?", "Some chats were never meant for a sister.", ["They choose now what is included|They choose now what's included.|+hide", "Everything is passed on|Everything is passed on."]),
    q("agrees", "Does the other person know, and did they agree?", "They find out on the worst day of their life.", ["They're asked now|They're asked now, and have to agree.|+approve", "They're told then|They're told when it happens."]),
    q("change", "How is it changed later?", "They had a falling out in 2029.", ["Any time, and they're reminded once a year|It can be changed at any time, and they're reminded once a year.|+alerts", "Any time|It can be changed at any time."]),
  ] },
  { id: "formany", name: "one person answers for a group", weight: 3.4,
    words: /\bfor (?:the |my |our )?(?:whole|entire|full) (?:family|group|room|team|class|floor|flat|gang)\b|\bone person (?:can |will |has to )?(?:repl\w+|pay\w*|book\w*|answer\w*|order\w*|decid\w*|fill\w*)\b|\bfor (?:all|everyone) (?:of us|in)\b|\bgroup booking\b/i, cards: [
    q("two", "What if two of them answer?", "Husband says four, wife says six.", ["The newest counts, and both see it|The newest counts, and both can see it.", "Only the first person can change it|Only the person who answered first can change it."]),
    q("each", "Do we need each name, or only how many?", "One of them is allergic, and one needs a wheelchair.", ["Only how many|Only the number is needed.", "A name and one note for each|A name and one note for each."]),
    q("one", "What if only one of them changes their mind?", "Five are coming now, not six.", ["The number can be changed until a day before|The number can be changed until a day before.", "All or nothing|It can only be cancelled for all."]),
    q("agree", "Do the others know that someone answered for them?", "\"I never said I'd come.\"", ["They're told|They're told, and can change their own part.|+alerts", "No|They aren't told."]),
    q("pays", "Who pays, and what if someone doesn't pay them back?", "One person has paid for six.", ["The one who answered pays for all|The person who answered pays for all.|+money", "Each pays their own|Each pays their own part.|+money"], (x) => x.money || /book|order/i.test(x.t)),
  ] },
  { id: "scale", name: "the amount changes and not everything follows", weight: 3,
    words: /\bany (?:no|number) of (?:people|ppl)\b|\bservings?\b|\bscal(?:e|es|ing) (?:up|down|it)\b|\bquantit(?:y|ies) for\b|\brecipe for \d+\b|\bhalf the (?:recipe|amount|quantity)\b/i, cards: [
    q("not", "What doesn't grow at the same rate?", "Ten times the food isn't ten times the salt or the time.", ["Those are marked, with \"check this\"|They're marked with \"check this yourself\".", "They have their own rule|They have their own rule."]),
    q("round", "What about 2.3 eggs?", "Some things only come whole.", ["Rounded up|Things that only come whole are rounded up.", "Shown as they are|They're shown as they are."]),
    q("most", "Is there a biggest and a smallest?", "For 300 people, nobody has that pot.", ["Up to 20|It works for up to 20.", "Any number, with a warning|Any number works, with a warning for big ones."]),
    q("units", "When does the unit change?", "150 teaspoons isn't useful.", ["By itself, to what's easy to measure|It changes to what's easy to measure.", "It stays the same|It stays the same."]),
  ] },
  { id: "strict", name: "a strict rule that needs exceptions", weight: 2.5,
    words: /\b(?:can'?t|cannot|can not|shouldn'?t|should not|mustn'?t|not allowed to|won'?t be able to|nobody can|no ?one can)\b.{0,40}|\bblock (?:insta\w*|apps?|youtube|games?|social media)\b|\block(?:s|ed)? me out\b|\bmandatory\b|\bcompulsory\b/i, cards: [
    q("except", "Who can make an exception, and does it show?", "There will be one in the first week.", ["Nobody|Nobody can make an exception.", "One person, and it shows why|One person can make an exception, and it shows why.|+admin"]),
    q("mistake", "What if the rule hits someone by mistake?", "The list was wrong, and today is the last day.", ["They can ask, and it's answered in a day|They can ask, and get an answer within a day.|+admin", "It stays|It stays as it is."]),
    q("already", "What about things that had started before?", "They'd already applied to three.", ["They go on|What had started before goes on.", "They stop too|They stop too."]),
    q("around", "How will people get around it?", "They'll use the website, another phone or a friend.", ["We say that it can't stop everything|It says that it can't stop everything.", "The usual ways are closed too|The usual ways around it are closed too."]),
    q("urgent", "What if they really need it right now?", "A call from home comes through the app that's blocked.", ["A way out that takes a minute|There's a way out, and it takes one minute.", "Calls always work|Calls always work."]),
  ] },
  { id: "swap", name: "two people swap", weight: 3.3,
    words: /\bswap\w*|\bexchang\w+|\btrad(?:e|es|ing)\b|\bcover (?:my|his|her|their|a) (?:shift|class|duty)\b/i, not: /\bexchange rate\b/i, cards: [
    q("official", "Does the official list change too?", "The app says one thing, and the ticket or register another.", ["No, and we say so|The official list doesn't change, and both are told.", "Someone in charge has to say yes|Someone in charge has to say yes.|+approve"]),
    q("back", "What if one of them changes their mind?", "The other has already told everyone.", ["Not after both said yes|After both said yes, it's fixed.", "Until a day before|It can be undone until a day before."]),
    q("equal", "What if the two aren't worth the same?", "A lower berth for an upper one, or Saturday night for Tuesday morning.", ["That's between them|That's between the two of them.", "They can add something|One can add money or a second one.|+money"]),
    q("noshow", "Whose fault is it if one doesn't turn up after the swap?", "The list still has the old name.", ["Whoever agreed to do it|Whoever agreed to do it is responsible.", "Whoever had it first|Whoever had it first is responsible."]),
    q("many", "What if three people want the same swap?", "The first yes wins, or do they get to choose?", ["The first yes|The first yes counts.", "The person who asked picks|The person who asked picks one."]),
    q("others", "Who else has to know?", "The guard, the teacher, or whoever sits next to them.", ["Nobody|Nobody else is told.", "The people it affects|The people it affects are told.|+alerts"]),
  ] },
  { id: "unsafe", name: "it opens something from someone else", weight: 3.2,
    words: /\brun(?:s|ning)? (?:it|my|his|their|the|a|any)\b.{0,20}\b(?:code|project|program|script|straight|on my)\b|\bopen .{0,24}\bfrom (?:a |the )?link\b|\bplug-?ins?\b|\bupload(?:s|ed|ing)? (?:any|files?|a file)\b|\battachments?\b|\bembed\w*|\bscan (?:any|a random)\b/i, cards: [
    q("harm", "What if it does harm?", "It can delete files or read passwords.", ["It runs in a closed space|It runs in a closed space that can't reach their files.", "A clear question first|They're asked first, and see who it's from."]),
    q("reach", "What can it get to?", "Files, camera, contacts or the whole internet.", ["Nothing, unless they allow it|It can't reach anything unless they allow it.", "What the app can reach|It can reach whatever the app can."]),
    q("changed", "What if it's changed after they opened it once?", "It was fine on Monday.", ["They're asked again|After a change, they're asked again.", "They keep the one they opened|They keep the version they opened.|+history"]),
    q("missing", "What if something it needs isn't there?", "\"Works on my laptop.\"", ["It says what's missing|It says what's missing.", "It brings what it needs|It brings what it needs."]),
    q("blame", "Who takes it down, and how fast?", "Forty people opened it in an hour.", ["It's stopped at the first report, then checked|It's stopped at the first report, then checked.|+report", "We look at it within a day|We look at it within a day.|+admin"]),
  ] },
  { id: "outside", name: "something outside can stop it", weight: 3.1,
    words: /\brain\w*\b|\bweather\b|\bbandh\b|\bcalled off\b|\bpower ?cuts?\b|\blight (?:chali )?(?:goes|went|gayi|comes)\b|\btraffic\b|\bholidays?\b|\bpostponed\b|\bcurfew\b|\bif (?:the )?(?:match|class|event|show|trip|flight|train|bus) (?:is|gets) (?:cancel\w*|late|delayed)\b/i, cards: [
    q("who", "Who decides that it's off, and until when?", "Everyone's looking at the same grey sky.", ["One named person, two hours before|One named person decides, two hours before.|+update", "The app, from the forecast|It's decided from the forecast."]),
    q("told", "What about people who are already on their way?", "They left an hour ago.", ["A call or an SMS, not only a notification|They're called or get an SMS.|+alerts", "A notification|They get a notification.|+alerts"]),
    q("money", "Who loses the money?", "The ground is paid for, and nobody played.", ["Everyone gets it back|Everyone gets it back.|+refund", "It counts for the next date|It counts for the next date.|+credit"], (x) => x.money || /ticket|book|class|trip|match/i.test(x.t)),
    q("moved", "Is it moved or dropped?", "The new date suits only half of them.", ["Dropped|It's dropped.", "Moved, and people can say no for free|It's moved, and people can say no for free."]),
    q("half", "What if it stops halfway?", "They got 40 minutes of an hour.", ["More than half counts as all|If more than half is done, it counts.", "They get the rest later|They get the rest later."]),
    q("days", "Where does the list of days off come from?", "Every college and state has its own.", ["Someone enters them once a term|Someone enters them once a term.|+calendar", "Each person marks their own|Each person marks their own."], (x) => /holiday/i.test(x.t)),
  ] },
  { id: "steps", name: "one step has to be finished before the next", weight: 2.9,
    words: /\bonly after\b|\bunlock\w*\b|\bfirst .{0,40}\bthen\b|\bstep by step\b|\bgoes to (?:the )?(?:next|hod|warden|principal|manager|accounts?)\b|\bafter (?:he|she|they|it) (?:is |are )?(?:finish\w*|done|complet\w*|approv\w*)\b|\bstages?\b|\bpipeline\b/i, cards: [
    q("stuck", "What if one step gets stuck?", "Everything after it waits, and nobody knows for whom.", ["It shows whose turn it is, and since when|It shows whose turn it is, and since when.|+status", "It moves on after 2 days|After 2 days, it moves on."]),
    q("back", "What if something before it was wrong?", "Step four finds a mistake from step one.", ["It goes back to that step|It goes back to that step.", "It's fixed where they are|It can be fixed where they are, and it shows.|+history"]),
    q("skip", "Can a step be left out?", "The person is on leave, and today is the last day.", ["No|No step can be left out.", "One person can, and it shows|One person can leave out a step, and it shows.|+admin"]),
    q("sees", "What does the person waiting see?", "\"In progress\" for nine days.", ["Which step, and how many are left|They see which step it's at, and how many are left.|+status", "Only when it's done|They're told only when it's done.|+alerts"]),
    q("cheat", "What counts as finished?", "People will click through it in ten seconds.", ["They press \"done\"|They press \"done\".", "Something has to show it|Something has to show it, like a score or a file."]),
  ] },
  { id: "stock", name: "the app and the real shelf don't agree", weight: 3.1,
    words: /\bstock\b(?! ?(?:market|price))|\binventory\b|\bshel(?:f|ves)\b|\bsold (?:offline|at the counter|in the shop)\b|\bhow many (?:are )?left\b|\bcopies (?:left|available)\b|\bavailable (?:in|at) (?:the )?(?:store|shop|library|canteen|medical)\b/i, cards: [
    q("counter", "What if it's sold at the counter in the same minute?", "The app says one left, and someone's holding it.", ["The counter wins, and the other gets their money back|The counter wins, and the other person gets their money back.|+refund", "The last two aren't sold in the app|The last two can't be bought in the app."]),
    q("counts", "Who keeps the number right, and how often?", "After a week, no list matches the shelf.", ["Someone counts once a week|Someone counts once a week.|+update", "Each sale changes it|Each sale changes it, at the counter too."]),
    q("wrong", "What if it says yes and it isn't there?", "They came all the way for it.", ["They can call before they come|They're asked to call before they come.", "It's kept aside after they ask|It's kept aside for them once they ask."]),
    q("broken", "How do broken or missing ones come off the list?", "Three are there, and one has no pages.", ["Someone marks it|Someone marks it.|+update", "People report it|People can report it.|+report"]),
    q("old", "How old can the number be?", "It was right this morning.", ["It shows when it was updated|It shows when it was last updated.", "\"Many\", \"few\" or \"none\"|It only says \"many\", \"few\" or \"none\"."]),
  ] },
  { id: "cash", name: "money is handed over outside the app", weight: 3,
    words: /\bcash\b(?! ?back)|\bcod\b|\bpaid? (?:him|her|them|the \w+)? ?(?:directly|by hand|outside)\b|\bmark(?:s|ed)? (?:it |them )?(?:as )?paid\b/i, cards: [
    q("says", "Who says that it was paid?", "One marks it, and the other never got it.", ["The person who got it|The person who got the money marks it.", "Both confirm|Both confirm it.|+approve"]),
    q("change", "What if nobody has change?", "₹500 for ₹140.", ["The rest goes to their balance|The rest goes to their balance in the app.|+credit", "They have to bring the right amount|They're asked to have the right amount."]),
    q("less", "What if it was less than it should be?", "₹50 is missing, and nobody counted.", ["The amount is typed in|The amount that was handed over is typed in.|+ledger", "It's sorted out between them|They sort it out between them."]),
    q("refuse", "What if they don't want it when it comes?", "The food is cooked and nobody pays.", ["Next time they pay before|Next time, they have to pay before.", "They're blocked after two times|After two times, they can't order any more.|+admin"], (x) => /cod|deliver|order/i.test(x.t)),
    q("later", "Can \"paid\" be changed back?", "It was marked by mistake.", ["Within a day, and the other sees it|It can be changed back within a day, and the other person sees it.|+history", "No|It can't be changed back."]),
  ] },
  { id: "priority", name: "some go before others", weight: 3,
    words: /\bpriorit\w+|\burgent(?:ly)?\b|\bvip\b|\bfirst (?:preference|priority|chance|access)\b|\bearly access\b|\bmost important\b|\bpremium (?:users?|members?) (?:first|get)\b|\b(?:final year|girls|seniors?|toppers?) (?:first|get first)\b/i, cards: [
    q("says", "Who says that it's urgent?", "If people can choose it themselves, everything is urgent.", ["They do, twice a month|They can say so twice a month.", "Someone else decides|Someone else decides.|+admin"]),
    q("waiting", "What about someone who's been waiting for a long time?", "There's always someone more important.", ["After 3 days, they go first|After 3 days of waiting, they go first.", "They keep waiting|They keep waiting."]),
    q("see", "Do the others see why?", "\"They were after me!\"", ["Yes, one word|One word shows why.", "No|It isn't shown."]),
    q("already", "What if someone is already being helped?", "Does it stop for the new one?", ["No, the new one is next|The new one is next.", "Yes, if it's an emergency|It stops only for an emergency."]),
    q("wrong", "What if it wasn't urgent at all?", "Without a price, it's free to say.", ["It counts as one of theirs|It counts as one of theirs.", "Nothing for now|Nothing happens for now."]),
  ] },
  { id: "trial", name: "free at first, then it costs", weight: 3.4,
    words: /\bfree trials?\b|\btrial\b|\bfirst (?:month|week|time|order|class|ride|session|\d+)\b.{0,12}\bfree\b|\bfree (?:for )?(?:the )?first\b|\bfree till\b|\bfreemium\b/i, cards: [
    q("before", "Are they told before the money goes?", "Most angry reviews start here.", ["3 days before|They're told 3 days before.|+alerts", "The day it happens|They're told on the day.|+alerts"]),
    q("again", "What stops them doing it again with a new account?", "A new email takes one minute.", ["Once per phone number|It works once for each phone number.", "Nothing for now|Nothing stops them yet."]),
    q("card", "Do they have to give a card or UPI at the start?", "Fewer will try it, but more will stay.", ["No, they're asked at the end|They're asked for it at the end.", "Yes|They have to add one at the start.|+money"]),
    q("cancel", "If they cancel on day 3, do they keep it until the end?", "They'll cancel early if it costs them nothing.", ["Yes, until the last day|They keep it until the last day.", "It ends straight away|It ends straight away."]),
    q("work", "What happens to what they made during it?", "Forty notes, and a door that's now closed.", ["They can look and take it with them|They can still look at it and take it with them.", "It's kept for 30 days|It's kept for 30 days."]),
  ] },
  { id: "reopen", name: "something closed comes back", weight: 3.3,
    words: /\bre-?open\w*\b|\bstill not (?:fixed|done|solved|working|came|come)\b|\bmarked (?:as )?(?:done|fixed|solved|resolved|closed)\b|\bclosed (?:it )?(?:without|but)\b/i, cards: [
    q("long", "Until when can it be opened again?", "The same tap leaks again in March.", ["7 days|It can be opened again for 7 days.", "A month, then it's a new one|After a month, it's a new one."]),
    q("who", "Who closes it?", "The person who says it's fixed isn't the one with the wet floor.", ["The person who asked|The person who asked closes it.", "Whoever fixed it, and the other can say no|Whoever fixed it closes it, and the other can say no for 3 days."]),
    q("place", "Does it go to the end of the line again?", "They've already waited for nine days.", ["No, it keeps its place|It keeps its old place.", "Yes|It goes to the end."]),
    q("silent", "What if they never say whether it's fixed?", "Hundreds stay open.", ["It closes after 3 days|It closes by itself after 3 days.", "It stays open|It stays open."]),
    q("same", "Does someone else look at it the second time?", "The same person will close it the same way.", ["The same person|The same person looks at it.", "Someone above them|Someone above them looks at it.|+admin"]),
  ] },
);

more("machine", [
  f("paid", "What if they paid and nothing came?", "The money's gone, and the packet is stuck.", ["The money comes back by itself within a day|If nothing came, the money comes back by itself.|+refund", "They press \"nothing came\"|They press \"nothing came\", and get it back.|+refund"], says(/pay|₹|buy|money/i)),
  f("athome", "What if someone else is still there?", "You left, and your sister is in the shower.", ["Only when everyone has left|It happens only when everyone has left.", "It asks first|It asks first.|+alerts"], says(/leave|left|out|away|empty|nobody/i)),
], /\b(?:drops?|gives?|dispens\w+) (?:the |out )?(?:chips|water|item|packet|snack)\b|\bac\b|\blights? (?:on|off)\b|\bfans? (?:on|off)\b/);
more("devices", [f("counted", "How do we know it isn't counted twice?", "Both of them saw the same thing.", ["At the same time, only one counts|At the same time, only one of them counts.", "They choose|They choose which one counts."], says(/total|count|step|both|sum/i))], /\bwatch\b.{0,30}\bphone\b/);
more("proof", [
  f("phonehere", "What if the phone is there and the person isn't?", "Four phones in one bag.", ["A second sign, now and then|Now and then, they have to tap something.", "We accept that|We accept that for now."], says(/phone|location|inside|bluetooth|wifi|gps/i)),
], /\bwhen (?:ur|your|my|the|their) phone is\b|\b(?:is|when) inside\b|\bnobody can (?:vote|do|enter) twice\b|\bnobody .{0,10} twice\b/);
more("behalf", [], /\bon (?:behalf|his place|her place)\b|\b(?:one|1) person .{0,20}\bfor (?:the )?(?:whole|all|everyone)\b/);
more("reward", [], /\b(?:₹|rs\.? ?)?\d+ ?(?:rs|rupees|₹)? for (?:u|you|ur|your)\b|\bjoin with (?:ur|your|my) code\b|\bgive .{0,14}(?:points?|rating) back\b/);
more("scarce", [], /\bfirst \d+ (?:people|users|students|customers|ppl|orders?)\b|\bonly for (?:the )?first\b/);
more("responders", [], /\b(?:every|all) (?:donors?|drivers?|volunteers?|tutors?|members?|helpers?) (?:nearby|gets?|near|around)\b/);
more("access", [], /\blet (?:my |the |our )?(?:maid|cook|driver|guest|friend|cousin|visitor|cleaner|plumber)s? in\b|\b(?:maid|cook|guests?|visitors?|cleaner)\b.{0,20}\b(?:in|enter|entry|daily|every)\b|\bstop sharing\b/);
more("guess", [], /\blearns?\b|\bon its own\b|\bby itself\b|\bfrom my (?:mock|marks|past|old)\b/);
more("instep", [], /\bsing\w*\b.{0,30}\btogether\b|\blive from\b|\btogether live\b/);
more("offline", [], /\blight (?:chali|chala|goes|went|gone|gayi)\b.{0,30}\b(?:test|exam|quiz)\b/);
more("leaves", [], /\bnobody (?:can|is left)\b.{0,20}\badd\b/);
more("seen", [], /\bgone (?:for|from) everyone\b|\beveryone who (?:took|saved|downloaded|has)\b/);
more("handover", [], /\bneighbou?rs?\b|\bmark(?:ed)? (?:it )?delivered\b/);

// Words that lead into the difficult part of a sentence: "even if ...", "but only ...", "when someone ..."
const HARD = /\b(?:even (?:if|when|after)|but|unless|until|till|only|without|with no|when|while|if|before|after|once|instead of|except|so that|even)\b/gi;
const PERIOD = /\b(month|week|semester|term|year|day|season|course)\b/i;

function twistContext(text, app, s, extra = {}) {
  const t = typeof written === "function" ? written(text) : text;
  const kind = extra.kind || "";
  const x = { t, app: ` ${app} `, s, kind, money: MONEY.test(t) || s.app === "money" || /\b(expense|payment|wallet|upi)\b/i.test(app), shared: SHARED.test(t) || SHARED.test(app), period: PERIOD.exec(t)?.[1].toLowerCase() || "month" };
  x.paid = Boolean(kind) || x.money || s.kind === "sub" || s.kind === "payment";
  return x;
}
function twistsIn(text, app, s, extra = {}) {
  const x = twistContext(text, app, s, extra);
  const { t } = x;
  const doors = [...t.matchAll(HARD)].map((m) => m.index);
  const found = TWISTS.map((w) => {
    const m = w.words.exec(t);
    if (!m || (w.not && w.not.test(t))) return null;
    // A match right after "even if" or "without" is the hard part itself
    const near = doors.some((d) => m.index >= d - 1 && m.index - d < 26) || HARD.test(m[0]);
    HARD.lastIndex = 0;
    // So is one with questions that fit the student's own words
    const close = w.cards.filter((c) => c.when?.close && c.when(x)).length;
    return { w, x, score: w.weight + (near ? 0.8 : 0) + Math.min(close, 3) * 0.3 };
  }).filter(Boolean).sort((a, b) => b.score - a.score);
  const strong = found.filter((o) => o.w.weight >= 3).length;
  return found.filter((o) => o.w.weight >= 2.55 || strong < 2 || (strong < 1));
}

function twistCards({ w, x }) {
  const put = (text) => text.replace(/\{period\}/g, x.period);
  // A question that fits something they wrote comes before one that always fits
  const fits = w.cards.filter((c) => !c.when || c.when(x));
  return [...fits.filter((c) => c.when?.close), ...fits.filter((c) => !c.when?.close)].map((c) => ({ id: `${w.id}~${c.id}`, from: "twist", twist: w.id, part: "core", rank: 1, ready: true, ask: put(c.ask), why: put(c.why),
    choices: c.choices.map((line) => { const [label, writes, does = ""] = line.split("|"); return { label: put(label), writes: put(writes), ...parse(does) }; }) }));
}
