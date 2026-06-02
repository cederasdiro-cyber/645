const repoOwner = 'cederasdiro-cyber';
const repoName = '645';
const branch = 'main';
const fileList = document.getElementById('file-list');
const status = document.getElementById('status');
const filterInput = document.getElementById('filter-input');
const refreshButton = document.getElementById('refresh-button');
const previewInfo = document.getElementById('preview-info');
const filePreview = document.getElementById('file-preview');
let repoTree = [];

async function fetchRepoTree() {
  status.textContent = 'Загрузка списка файлов...';
  const url = `https://api.github.com/repos/${repoOwner}/${repoName}/git/trees/${branch}?recursive=1`;
  const response = await fetch(url);
  if (!response.ok) {
    throw new Error(`GitHub API error ${response.status}`);
  }
  return response.json();
}

function formatType(treeItem) {
  return treeItem.type === 'tree' ? 'Папка' : 'Файл';
}

function renderFiles(files) {
  fileList.innerHTML = '';
  if (!files.length) {
    fileList.innerHTML = '<tr><td colspan="4">Файлы не найдены.</td></tr>';
    return;
  }

  files.forEach(file => {
    const tr = document.createElement('tr');
    const pathCell = document.createElement('td');
    const typeCell = document.createElement('td');
    const shaCell = document.createElement('td');
    const actionCell = document.createElement('td');

    pathCell.textContent = file.path;
    typeCell.textContent = formatType(file);
    shaCell.textContent = file.sha;

    const viewLink = document.createElement('a');
    viewLink.href = '#';
    viewLink.textContent = 'Просмотр';
    viewLink.addEventListener('click', async event => {
      event.preventDefault();
      if (file.type === 'tree') {
        previewInfo.textContent = 'Это папка. Выберите файл для просмотра.';
        filePreview.textContent = '';
        return;
      }
      await previewFile(file.path);
    });

    const rawLink = document.createElement('a');
    rawLink.href = `https://raw.githubusercontent.com/${repoOwner}/${repoName}/${branch}/${file.path}`;
    rawLink.target = '_blank';
    rawLink.textContent = 'Открыть на GitHub';
    rawLink.style.marginLeft = '1rem';

    actionCell.appendChild(viewLink);
    actionCell.appendChild(rawLink);

    tr.appendChild(pathCell);
    tr.appendChild(typeCell);
    tr.appendChild(shaCell);
    tr.appendChild(actionCell);
    fileList.appendChild(tr);
  });
}

function filterFiles(files, query) {
  if (!query) return files;
  return files.filter(file => file.path.toLowerCase().includes(query.toLowerCase()));
}

async function previewFile(path) {
  previewInfo.textContent = `Загрузка ${path}...`;
  filePreview.textContent = '';
  try {
    const rawUrl = `https://raw.githubusercontent.com/${repoOwner}/${repoName}/${branch}/${path}`;
    const response = await fetch(rawUrl);
    if (!response.ok) {
      throw new Error(`Ошибка загрузки файла ${response.status}`);
    }
    const text = await response.text();
    filePreview.textContent = text.slice(0, 200000);
    previewInfo.textContent = `Просмотр ${path} (${text.length} символов)`;
  } catch (error) {
    previewInfo.textContent = `Ошибка просмотра файла: ${error.message}`;
  }
}

async function loadRepoFiles() {
  try {
    if (!repoTree.length) {
      const data = await fetchRepoTree();
      repoTree = data.tree.sort((a, b) => a.path.localeCompare(b.path));
    }
    const filtered = filterFiles(repoTree, filterInput.value);
    renderFiles(filtered);
    status.textContent = `Найдено ${filtered.length} элементов. Последнее обновление: ${new Date().toLocaleTimeString('ru-RU')}`;
  } catch (error) {
    status.textContent = `Ошибка: ${error.message}`;
    fileList.innerHTML = '<tr><td colspan="4">Не удалось загрузить репозиторий.</td></tr>';
  }
}

refreshButton.addEventListener('click', async () => {
  repoTree = [];
  await loadRepoFiles();
});
filterInput.addEventListener('input', () => {
  const filtered = filterFiles(repoTree, filterInput.value);
  renderFiles(filtered);
});
loadRepoFiles();
