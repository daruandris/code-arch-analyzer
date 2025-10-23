document.querySelector("#upload_form").addEventListener("submit", async (e) => {
    e.preventDefault()
    const folderPath = document.querySelector("#path_input").value

    const res = await fetch('/analyze', {
        method: 'POST',
        headers: {'Content-type' : 'application/json'},
        body: JSON.stringify({path : folderPath})
    })

    const result = await res.json()
    console.log(result)
})