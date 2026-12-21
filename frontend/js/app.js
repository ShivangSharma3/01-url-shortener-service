const form = document.querySelector('#create');
const notice = document.querySelector('#notice');
const list = document.querySelector('#links');
const key = 'shortform.links';
let links = JSON.parse(localStorage.getItem(key) || '[]');

async function send(path, options) {
  const response = await fetch(path, options);
  if (response.status === 204) return;
  const data = await response.json();
  if (!response.ok) throw Error(typeof data.detail === 'string' ? data.detail : 'Check your URL and alias.');
  return data;
}

function action(label, handler) {
  const button = document.createElement('button');
  button.className = 'sub';
  button.textContent = label;
  button.onclick = async () => {
    try { await handler(); } catch (error) { notice.textContent = error.message; }
  };
  return button;
}

function render() {
  list.replaceChildren();
  for (const link of links) {
    const row = document.createElement('article');
    row.className = 'link';
    const info = document.createElement('div');
    const anchor = document.createElement('a');
    anchor.href = '/' + encodeURIComponent(link.short_code);
    anchor.textContent = anchor.href;
    anchor.target = '_blank';
    anchor.rel = 'noopener';
    const destination = document.createElement('p');
    destination.textContent = link.original_url;
    const visits = document.createElement('span');
    visits.textContent = 'Checking visits…';
    info.append(anchor, destination, visits);
    const path = '/links' + anchor.pathname;
    const headers = {Authorization: 'Bearer ' + link.management_token};
    send(path + '/stats', {headers}).then(data => {
      visits.textContent = data.clicks + ' visits · ' + (data.expires_at ?
        'Expires ' + new Date(data.expires_at * 1000).toLocaleString() : 'No expiration');
    }).catch(error => { visits.textContent = error.message; });
    row.append(info, action('Copy', async () => {
      await navigator.clipboard.writeText(anchor.href);
      notice.textContent = 'Short link copied.';
    }), action('Delete', async () => {
      if (!confirm('Delete /' + link.short_code + '?')) return;
      const response = await fetch(path, {method:'DELETE', headers});
      if (!response.ok && response.status !== 404) throw Error('Unable to delete this link.');
      links = links.filter(item => item !== link);
      localStorage.setItem(key, JSON.stringify(links));
      render();
      notice.textContent = 'Link removed.';
    }));
    list.append(row);
  }
}

form.onsubmit = async event => {
  event.preventDefault();
  const values = new FormData(form);
  const payload = {url:values.get('url')};
  if (values.get('alias')) payload.alias = values.get('alias');
  if (values.get('expires')) payload.expires_in_seconds = Number(values.get('expires'));
  form.querySelector('button').disabled = true;
  try {
    const link = await send('/shorten', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(payload)});
    links.unshift(link);
    render();
    localStorage.setItem(key, JSON.stringify(links));
    form.reset();
    notice.textContent = 'Short link created.';
  } catch (error) { notice.textContent = error.message; }
  finally { form.querySelector('button').disabled = false; }
};
document.querySelector('#refresh').onclick = render;
render();
