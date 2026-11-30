(() => {
  const base = '';
  const file = document.getElementById('demo-file');
  const engine = document.getElementById('demo-engine');
  const threshold = document.getElementById('demo-threshold');
  const value = document.getElementById('demo-threshold-value');
  const start = document.getElementById('demo-start');
  const samples = document.querySelectorAll('[data-sample]');
  const status = document.getElementById('demo-status');
  const original = document.getElementById('demo-original');
  const result = document.getElementById('demo-result');
  const originalEmpty = document.getElementById('demo-original-empty');
  const resultEmpty = document.getElementById('demo-result-empty');
  let ready = false;

  threshold.oninput = () => value.textContent = Number(threshold.value).toFixed(2);
  function preview(src) {
    if (original.src.startsWith('blob:')) URL.revokeObjectURL(original.src);
    original.src = src;
    original.hidden = false;
    originalEmpty.hidden = true;
    result.hidden = true;
    resultEmpty.hidden = false;
  }

  file.onchange = () => {
    if (!file.files[0]) return;
    preview(URL.createObjectURL(file.files[0]));
    status.textContent = ready ? '图片已选择，可以开始识别。' : '图片已选择，等待模型服务连接。';
    start.disabled = !ready;
  };

  fetch(base + '/gradio_api/info').then(r => {
    if (!r.ok) throw Error('服务未就绪');
    ready = true;
    start.disabled = !file.files.length;
    samples.forEach(button => button.disabled = false);
    status.textContent = '模型服务已连接。';
  }).catch(() => status.textContent = '模型服务未连接，请稍后再试。');

  async function recognize(sample) {
    const image = file.files[0];
    if (!ready || (!sample && !image)) return;
    if (!sample && image.size > 15 * 1024 * 1024) { status.textContent = '图片超过 15 MB，请换一张。'; return; }
    start.disabled = file.disabled = engine.disabled = threshold.disabled = true;
    samples.forEach(button => button.disabled = true);
    result.hidden = true;
    resultEmpty.hidden = false;
    try {
      let input;
      if (sample) {
        status.textContent = '正在读取样例…';
        input = await fetch(base + '/demo-sample/' + sample, {method: 'POST'});
      } else {
        status.textContent = '正在上传图片…';
        const body = new FormData();
        body.append('files', image);
        input = await fetch(base + '/gradio_api/upload', {method: 'POST', body});
      }
      if (!input.ok) throw Error(sample ? '样例读取失败' : '图片上传失败');
      const path = (await input.json())[0];
      status.textContent = '模型正在识别…';
      const call = await fetch(base + '/gradio_api/call/' + engine.value, {
        method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({data: [{path, meta: {_type: 'gradio.FileData'}}, Number(threshold.value)]})
      });
      if (!call.ok) throw Error('模型调用失败');
      const {event_id} = await call.json();
      const response = await fetch(base + '/gradio_api/call/' + engine.value + '/' + event_id);
      if (!response.ok) throw Error('未能获取识别结果');
      const event = (await response.text()).split(/\r?\n\r?\n/).find(x => x.startsWith('event: complete'));
      if (!event) throw Error('模型未返回结果');
      const output = JSON.parse(event.split(/\r?\n/).find(x => x.startsWith('data: ')).slice(6));
      result.src = new URL(output[0].url).pathname;
      await result.decode();
      result.hidden = false;
      resultEmpty.hidden = true;
      status.textContent = '识别完成。检测框上显示类别与置信度。';
    } catch (error) {
      status.textContent = '识别失败：' + error.message;
    } finally {
      file.disabled = engine.disabled = threshold.disabled = false;
      start.disabled = !file.files.length;
      samples.forEach(button => button.disabled = false);
    }
  }

  start.onclick = () => recognize();
  samples.forEach(button => button.onclick = () => {
    const {sample, engine: mode} = button.dataset;
    file.value = '';
    engine.value = mode;
    preview('assets/demo-samples/' + sample + '.jpg');
    recognize(sample);
  });
})();
