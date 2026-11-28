/**
 * ReUse AI - пощенски уебхук (Google Apps Script).
 *
 * Изпраща кодовете и кандидатурите ОТ reuseai.project@gmail.com по HTTPS, защото безплатният Render
 * блокира SMTP. Приема само заявки, подписани с общата тайна (HMAC-SHA256), не по-стари от 5 минути
 * и всяка само веднъж.
 *
 * ИНСТАЛИРАНЕ (веднъж)
 *  1. Влез в Google КАТО reuseai.project@gmail.com и отвори https://script.google.com -> New project.
 *  2. Изтрий съдържанието на Code.gs и постави целия този файл. Запази (Ctrl+S).
 *  3. Project Settings (зъбчатото колело) -> Script properties -> Add script property:
 *        Property: WEBHOOK_SECRET      Value: същото, което е EMAIL_WEBHOOK_SECRET в Render
 *     (тайната НЕ се пише в кода).
 *  4. В редактора избери функцията "authorize" -> Run -> разреши изпращането на имейли.
 *  5. Deploy -> New deployment -> тип "Web app":  Execute as: Me   |   Who has access: Anyone
 *  6. Копирай адреса "Web app URL" (завършва на /exec) в Render като EMAIL_WEBHOOK_URL.
 *
 * След промяна на кода: Deploy -> Manage deployments -> редактирай -> Version: New version.
 * Лимит на Google за обикновен Gmail: около 100 получатели на денонощие.
 */

var MAX_AGE_SECONDS = 300;
var SENDER_NAME = 'ReUse AI';

/** Пусни веднъж от редактора, за да дадеш разрешение за изпращане. Нищо не изпраща. */
function authorize() {
  console.log('Оставащи имейли за днес: ' + MailApp.getRemainingDailyQuota());
}

function doPost(e) {
  try {
    return reply(handle(e));
  } catch (error) {
    console.error('ReUse webhook: ' + (error && error.name));
    return reply({ ok: false, error: 'failed' });
  }
}

function handle(e) {
  var secret = PropertiesService.getScriptProperties().getProperty('WEBHOOK_SECRET');
  if (!secret || secret.trim().length < 32) return { ok: false, error: 'not-configured' };

  var body = JSON.parse(e.postData.contents);
  if (typeof body.payload !== 'string' || typeof body.signature !== 'string') return { ok: false, error: 'bad-request' };
  if (!sameText(hmacHex(body.payload, secret.trim()), body.signature)) return { ok: false, error: 'bad-signature' };

  var data = JSON.parse(body.payload);
  var age = Math.abs(Date.now() / 1000 - Number(data.ts));
  if (!(age <= MAX_AGE_SECONDS)) return { ok: false, error: 'stale' };
  if (!firstUse(String(data.nonce))) return { ok: false, error: 'replay' };

  if (data.action === 'ping') return { ok: true, remaining: MailApp.getRemainingDailyQuota() };
  if (data.action !== 'send') return { ok: false, error: 'bad-request' };
  // Точно един получател: без запетаи, интервали и скоби.
  if (!/^[^\s@,;<>"]+@[^\s@,;<>"]+$/.test(String(data.to))) return { ok: false, error: 'bad-recipient' };
  if (MailApp.getRemainingDailyQuota() < 1) return { ok: false, error: 'quota' };

  var message = {
    to: data.to,
    subject: String(data.subject),
    body: String(data.text),
    htmlBody: String(data.html),
    name: SENDER_NAME
  };
  if (data.replyTo) message.replyTo = String(data.replyTo);
  MailApp.sendEmail(message);
  return { ok: true };
}

function firstUse(nonce) {
  var lock = LockService.getScriptLock();
  lock.waitLock(10000);
  try {
    var cache = CacheService.getScriptCache();
    if (cache.get('n:' + nonce)) return false;
    cache.put('n:' + nonce, '1', MAX_AGE_SECONDS * 2);
    return true;
  } finally {
    lock.releaseLock();
  }
}

function hmacHex(text, secret) {
  return Utilities.computeHmacSha256Signature(text, secret, Utilities.Charset.UTF_8)
    .map(function (b) { return ('0' + (b & 255).toString(16)).slice(-2); })
    .join('');
}

/** Сравнение без ранно излизане. */
function sameText(a, b) {
  var difference = a.length ^ b.length;
  for (var i = 0; i < a.length; i++) difference |= a.charCodeAt(i) ^ b.charCodeAt(i % (b.length || 1));
  return difference === 0;
}

function reply(result) {
  return ContentService.createTextOutput(JSON.stringify(result)).setMimeType(ContentService.MimeType.JSON);
}
