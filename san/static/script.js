document.addEventListener('DOMContentLoaded', function() {
    const fileInput = document.getElementById('file-input');
    const folderInput = document.getElementById('folder-input');
    const uploadArea = document.getElementById('upload-area');
    const addFolderLink = document.getElementById('add-folder-link');
    const fileList = document.getElementById('file-list');
    const fileListPlaceholder = document.getElementById('file-list-placeholder');
    const submitBtn = document.getElementById('submit-btn');
    const uploadForm = document.getElementById('upload-form');
    const zipInput = document.getElementById('zip-input');
    const loadingSpinner = document.getElementById('loading-spinner');

    let stagedFiles = [];

    // --- Event Listeners ---
    // Trigger file/folder inputs
    uploadArea.addEventListener('click', () => fileInput.click());
    addFolderLink.addEventListener('click', (e) => {
        e.preventDefault();
        e.stopPropagation(); // Prevents the parent click event
        folderInput.click();
    });

    // Handle file/folder selection
    fileInput.addEventListener('change', () => handleFiles(fileInput.files));
    folderInput.addEventListener('change', () => handleFiles(folderInput.files));
    
    // Handle file removal using event delegation
    fileList.addEventListener('click', (e) => {
        if (e.target.classList.contains('remove-btn')) {
            const pathToRemove = e.target.dataset.path;
            removeFile(pathToRemove);
        }
    });
    
    // Handle form submission
    submitBtn.addEventListener('click', createAndSubmitZip);

    // --- Core Functions ---
    function handleFiles(files) {
        for (const file of files) {
            const path = file.webkitRelativePath || file.name;
            // Prevent duplicates
            if (!stagedFiles.some(f => (f.webkitRelativePath || f.name) === path)) {
                stagedFiles.push(file);
            }
        }
        updateFileList();
    }

    function removeFile(pathToRemove) {
        stagedFiles = stagedFiles.filter(file => (file.webkitRelativePath || file.name) !== pathToRemove);
        updateFileList();
    }

    function updateFileList() {
        fileList.innerHTML = ''; // Clear the list

        if (stagedFiles.length === 0) {
            fileListPlaceholder.style.display = 'block';
            submitBtn.disabled = true;
        } else {
            fileListPlaceholder.style.display = 'none';
            stagedFiles.forEach(file => {
                const path = file.webkitRelativePath || file.name;
                const li = document.createElement('li');
                li.innerHTML = `<span>${path}</span><button class="remove-btn" data-path="${path}">&times;</button>`;
                fileList.appendChild(li);
            });
            submitBtn.disabled = false;
        }
    }

    async function createAndSubmitZip() {
        if (stagedFiles.length === 0) return;

        loadingSpinner.style.display = 'block';
        submitBtn.disabled = true;

        const zip = new JSZip();
        stagedFiles.forEach(file => {
            const path = file.webkitRelativePath || file.name;
            zip.file(path, file);
        });

        const blob = await zip.generateAsync({ type: 'blob' });
        const zipFile = new File([blob], 'integrity_package.zip', { type: 'application/zip' });
        const dataTransfer = new DataTransfer();
        dataTransfer.items.add(zipFile);
        zipInput.files = dataTransfer.files;
        
        loadingSpinner.style.display = 'none';
        uploadForm.submit();
    }
});