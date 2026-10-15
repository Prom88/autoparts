// Конфигурация
const API_BASE_URL = window.location.origin
let currentCarModel = ''

// Элементы DOM
const carModelInput = document.getElementById('carModelInput')
const searchBtn = document.getElementById('searchBtn')
const resultsContainer = document.getElementById('resultsContainer')
const resultsContent = document.getElementById('resultsContent')
const resultsTitle = document.getElementById('resultsTitle')
const closeResultsBtn = document.getElementById('closeResultsBtn')
const statusMessage = document.getElementById('statusMessage')
const suggestionButtons = document.querySelectorAll('.suggestion-btn')

// ==================== ИНИЦИАЛИЗАЦИЯ ====================
document.addEventListener('DOMContentLoaded', () => {
	updateStatus('Готов к работе. Введите название автомобиля')
	setupEventListeners()
})

// ==================== НАСТРОЙКА ОБРАБОТЧИКОВ ====================
function setupEventListeners() {
	// Поиск по кнопке
	searchBtn.addEventListener('click', handleSearch)

	// Поиск по Enter
	carModelInput.addEventListener('keypress', (e) => {
		if (e.key === 'Enter') handleSearch()
	})

	// Закрытие результатов
	closeResultsBtn.addEventListener('click', hideResults)

	// Быстрые подсказки
	suggestionButtons.forEach((button) => {
		button.addEventListener('click', () => {
			const carModel = button.getAttribute('data-model')
			carModelInput.value = carModel
			handleSearch(carModel)
		})
	})

	// API кнопки
	document.querySelectorAll('.api-btn').forEach((button) => {
		button.addEventListener('click', () => handleApiButton(button))
	})
}

// ==================== ОСНОВНЫЕ ФУНКЦИИ ====================

// Обработка поиска
function handleSearch() {
	const carModel = carModelInput.value.trim()
	if (!carModel) {
		updateStatus('⚠️ Введите название автомобиля', 'warning')
		carModelInput.focus()
		return
	}
	searchParts(carModel)
}

// Обработка API кнопок
async function handleApiButton(button) {
	const endpoint = button.getAttribute('data-endpoint')
	const needsInput = button.hasAttribute('data-needs-input')
	const needsTwoInputs = button.hasAttribute('data-needs-two-inputs')

	if (needsTwoInputs) {
		showComparisonModal()
		return
	}

	if (needsInput) {
		const carModel = carModelInput.value.trim()
		if (!carModel) {
			updateStatus('⚠️ Сначала введите автомобиль', 'warning')
			carModelInput.focus()
			return
		}
		await callAPIEndpoint(endpoint, carModel)
	}
}

// Поиск запчастей
async function searchParts(carModel) {
	updateStatus(`🔍 Поиск запчастей для "${carModel}"...`, 'info')
	showLoading()

	try {
		const response = await fetch(
			`${API_BASE_URL}/parts/${encodeURIComponent(carModel)}`
		)
		if (!response.ok) throw new Error(`Ошибка ${response.status}`)

		const data = await response.json()
		displayPartsResults(data, carModel)
		updateStatus(`✅ Найдено ${data.total_parts} запчастей`, 'success')
	} catch (error) {
		updateStatus(`❌ ${error.message}`, 'error')
		showError(error.message, carModel)
	}
}

// Вызов API эндпоинта
async function callAPIEndpoint(endpoint, carModel) {
	updateStatus(`Загрузка данных...`, 'info')
	showLoading()

	try {
		const response = await fetch(
			`${API_BASE_URL}${endpoint}${encodeURIComponent(carModel)}`
		)
		if (!response.ok) throw new Error(`Ошибка ${response.status}`)

		const data = await response.json()

		// Определяем тип данных и отображаем
		if (endpoint.includes('/parts/')) {
			displayPartsResults(data, carModel)
		} else if (endpoint.includes('/body-parts/')) {
			displayBodyPartsResults(data, carModel)
		} else if (endpoint.includes('/statistics/')) {
			displayStatisticsResults(data, carModel)
		} else if (endpoint.includes('/manufacturers/')) {
			displayManufacturersResults(data, carModel)
		} else if (endpoint.includes('/expensive/')) {
			displayExpensivePartsResults(data, carModel)
		} else if (endpoint.includes('/cheapest/')) {
			displayCheapestPartsResults(data, carModel)
		} else if (endpoint.includes('/consumables/')) {
			displayConsumablesResults(data, carModel)
		}

		updateStatus(`✅ Данные загружены`, 'success')
	} catch (error) {
		updateStatus(`❌ ${error.message}`, 'error')
	}
}

// ==================== ОТОБРАЖЕНИЕ РЕЗУЛЬТАТОВ ====================

// Отображение всех запчастей
function displayPartsResults(data, carModel) {
	currentCarModel = carModel
	resultsContainer.style.display = 'block'

	const carBrand = data.car_brand || ''
	const carModelName = data.car_model || carModel

	resultsTitle.textContent = `Запчасти для ${carBrand} ${carModelName}`

	let html = `
        <div class="results-summary">
            <div class="stats-grid">
                <div class="stat-card">
                    <div class="stat-label">Всего запчастей</div>
                    <div class="stat-value">${data.total_parts || 0}</div>
                </div>
                <div class="stat-card">
                    <div class="stat-label">В наличии</div>
                    <div class="stat-value">${data.parts_in_stock || 0}</div>
                </div>
                <div class="stat-card">
                    <div class="stat-label">Категорий</div>
                    <div class="stat-value">${data.categories_count || 0}</div>
                </div>
                <div class="stat-card">
                    <div class="stat-label">Диапазон цен</div>
                    <div class="stat-value">${
											data.total_price_range || '0 - 0 руб.'
										}</div>
                </div>
            </div>
    `

	if (data.parts && data.parts.length > 0) {
		// Группируем по категориям
		const partsByCategory = {}
		data.parts.forEach((part) => {
			const category = part.category || 'Неизвестно'
			if (!partsByCategory[category]) partsByCategory[category] = []
			partsByCategory[category].push(part)
		})

		html += `<div class="parts-by-category">`

		Object.entries(partsByCategory).forEach(([category, parts]) => {
			html += `
                <div class="category-section">
                    <h4><i class="fas fa-folder"></i> ${category} (${parts.length})</h4>
                    <div class="parts-list">
            `

			parts.forEach((part) => {
				html += createPartCard(part)
			})

			html += `
                    </div>
                </div>
            `
		})

		html += `</div>`
	} else {
		html += `
            <div style="text-align: center; padding: 40px; color: #666;">
                <i class="fas fa-search" style="font-size: 48px; margin-bottom: 20px; opacity: 0.5;"></i>
                <h4>Запчасти не найдены</h4>
            </div>
        `
	}

	html += `</div>`
	resultsContent.innerHTML = html
	resultsContainer.scrollIntoView({ behavior: 'smooth' })
}

// Отображение кузовных деталей

function displayBodyPartsResults(data, carModel) {
	resultsContainer.style.display = 'block'
	resultsTitle.textContent = `Кузовные детали для ${carModel}`

	const bodyParts = data.body_parts || []

	let html = `
        <div style="margin-bottom: 25px;">
            <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 15px; margin-bottom: 25px;">
                <div style="background: linear-gradient(135deg, #1a2980 0%, #26d0ce 100%); color: white; padding: 20px; border-radius: 12px; text-align: center;">
                    <div style="font-size: 12px; margin-bottom: 5px;">Всего деталей</div>
                    <div style="font-size: 32px; font-weight: bold;">${bodyParts.length}</div>
                </div>
                
                </div>
            </div>
    `

	if (bodyParts.length > 0) {
		html += `<div class="parts-list">`
		bodyParts.forEach((part) => {
			html += createPartCard(part)
		})
		html += `</div>`
	} else {
		html += `
            <div style="text-align: center; padding: 40px; color: #666;">
                <i class="fas fa-car-crash" style="font-size: 48px; margin-bottom: 20px; opacity: 0.5;"></i>
                <h4>Кузовные детали не найдены</h4>
            </div>
        `
	}

	html += `</div>`
	resultsContent.innerHTML = html
	resultsContainer.scrollIntoView({ behavior: 'smooth' })
}

// Отображение статистики
function displayStatisticsResults(data, carModel) {
	resultsContainer.style.display = 'block'
	resultsTitle.textContent = `Статистика для ${carModel}`

	let html = `
        <div style="text-align: center;">
            <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 20px; margin: 30px 0;">
    `

	Object.entries(data).forEach(([key, value]) => {
		const label = key
			.replace(/_/g, ' ')
			.replace(/\b\w/g, (l) => l.toUpperCase())
		html += `
            <div class="stat-card" style="background: white; border: 1px solid #e0e0e0;">
                <div class="stat-label">${label}</div>
                <div class="stat-value">${
									key === 'min_price' ||
									key === 'max_price' ||
									key === 'avg_price'
										? formatPrice(value)
										: value
								}</div>
            </div>
        `
	})

	html += `
            </div>
        </div>
    `

	resultsContent.innerHTML = html
	resultsContainer.scrollIntoView({ behavior: 'smooth' })
}

// Отображение производителей
function displayManufacturersResults(data, carModel) {
	resultsContainer.style.display = 'block'
	resultsTitle.textContent = `Производители для ${carModel}`

	const manufacturers = data.manufacturers || []

	let html = `
        <div style="margin-bottom: 25px;">
            <div style="background: linear-gradient(135deg, #1a2980 0%, #26d0ce 100%); 
                     color: white; padding: 20px; border-radius: 12px; text-align: center; margin-bottom: 25px;">
                <div style="font-size: 12px; margin-bottom: 5px;">Всего производителей</div>
                <div style="font-size: 32px; font-weight: bold;">${manufacturers.length}</div>
            </div>
    `

	if (manufacturers.length > 0) {
		html += `<div class="manufacturers-list">`
		manufacturers.forEach((manufacturer) => {
			html += `
                <div style="background: white; border-radius: 10px; padding: 20px; margin-bottom: 15px; 
                         border-left: 4px solid #1a2980; box-shadow: 0 2px 8px rgba(0,0,0,0.1);">
                    <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px;">
                        <h5 style="margin: 0; color: #333;">${
													manufacturer.manufacturer
												}</h5>
                        <div style="font-size: 18px; font-weight: bold; color: #1a2980;">
                            ${formatPrice(manufacturer.avg_price || 0)}
                        </div>
                    </div>
                    <div style="display: flex; flex-wrap: wrap; gap: 15px; color: #666; font-size: 14px;">
                        <div><i class="fas fa-globe"></i> ${
													manufacturer.country || 'Неизвестно'
												}</div>
                        <div><i class="fas fa-boxes"></i> ${
													manufacturer.parts_count || 0
												} запчастей</div>
                        ${
													manufacturer.quality_rating
														? `
                            <div><i class="fas fa-star"></i> Рейтинг: ${'★'.repeat(
															manufacturer.quality_rating
														)}</div>
                        `
														: ''
												}
                    </div>
                </div>
            `
		})
		html += `</div>`
	} else {
		html += `
            <div style="text-align: center; padding: 40px; color: #666;">
                <i class="fas fa-industry" style="font-size: 48px; margin-bottom: 20px; opacity: 0.5;"></i>
                <h4>Производители не найдены</h4>
            </div>
        `
	}

	html += `</div>`
	resultsContent.innerHTML = html
	resultsContainer.scrollIntoView({ behavior: 'smooth' })
}

// Отображение самых дорогих запчастей
function displayExpensivePartsResults(data, carModel) {
	displayPricePartsResults(data, carModel, 'дорогих')
}

// Отображение самых дешевых запчастей
function displayCheapestPartsResults(data, carModel) {
	displayPricePartsResults(data, carModel, 'дешевых')
}

// Общая функция для отображения дорогих/дешевых запчастей
function displayPricePartsResults(data, carModel, type) {
	resultsContainer.style.display = 'block'
	resultsTitle.textContent = `Самые ${type} запчасти для ${carModel}`

	const parts = data.parts || []

	let html = `
        <div style="margin-bottom: 25px;">
            <div style="background: linear-gradient(135deg, #1a2980 0%, #26d0ce 100%); 
                     color: white; padding: 20px; border-radius: 12px; text-align: center; margin-bottom: 25px;">
                <div style="font-size: 12px; margin-bottom: 5px;">Всего запчастей</div>
                <div style="font-size: 32px; font-weight: bold;">${parts.length}</div>
            </div>
    `

	if (parts.length > 0) {
		html += `<div class="parts-list">`
		parts.forEach((part) => {
			html += createPartCard(part)
		})
		html += `</div>`
	} else {
		html += `
            <div style="text-align: center; padding: 40px; color: #666;">
                <i class="fas fa-search" style="font-size: 48px; margin-bottom: 20px; opacity: 0.5;"></i>
                <h4>Запчасти не найдены</h4>
            </div>
        `
	}

	html += `</div>`
	resultsContent.innerHTML = html
	resultsContainer.scrollIntoView({ behavior: 'smooth' })
}

// ==================== ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ====================

// Создание карточки запчасти
function createPartCard(part) {
	const stockColor = getStockColor(part.quantity_in_stock)
	const stockText = getStockStatus(part.quantity_in_stock)

	return `
        <div class="part-item" style="border-left: 4px solid ${stockColor};">
            <div style="display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 15px;">
                <div style="flex: 1;">
                    <h5><i class="fas fa-cog"></i> ${
											part.part_name || 'Без названия'
										}</h5>
                    ${part.description ? `<p>${part.description}</p>` : ''}
                </div>
                <div style="text-align: right;">
                    <div style="font-size: 24px; font-weight: bold; color: #1a2980;">
                        ${formatPrice(part.price || 0)}
                    </div>
                    <div style="font-size: 12px; color: #666;">
                        <i class="fas fa-barcode"></i> ${
													part.part_number || 'N/A'
												}
                    </div>
                </div>
            </div>
            
            <div style="display: flex; flex-wrap: wrap; gap: 15px; font-size: 14px; color: #666;">
                <div><i class="fas fa-industry"></i> ${
									part.manufacturer || 'Неизвестно'
								}</div>
                <div><i class="fas fa-boxes"></i> ${stockText} (${
		part.quantity_in_stock || 0
	} шт.)</div>
                ${
									part.category
										? `<div><i class="fas fa-tag"></i> ${part.category}</div>`
										: ''
								}
            </div>
        </div>
    `
}

// Модальное окно для сравнения
function showComparisonModal() {
	const modal = document.getElementById('comparisonModal')
	const secondCarInput = document.getElementById('secondCarInput')
	const closeModalBtn = document.getElementById('closeModalBtn')
	const cancelCompareBtn = document.getElementById('cancelCompareBtn')
	const confirmCompareBtn = document.getElementById('confirmCompareBtn')

	modal.style.display = 'flex'
	secondCarInput.value = ''
	secondCarInput.focus()

	// Обработчики для модального окна
	const closeModal = () => (modal.style.display = 'none')

	closeModalBtn.onclick = closeModal
	cancelCompareBtn.onclick = closeModal

	confirmCompareBtn.onclick = async () => {
		const car1 = carModelInput.value.trim()
		const car2 = secondCarInput.value.trim()

		if (!car1 || !car2) {
			alert('Введите названия обоих автомобилей')
			return
		}

		closeModal()
		await compareCars(car1, car2)
	}
}

// Сравнение автомобилей
async function compareCars(car1, car2) {
	updateStatus(`Сравнение ${car1} и ${car2}...`, 'info')
	showLoading()

	try {
		const response = await fetch(
			`${API_BASE_URL}/compare/${encodeURIComponent(car1)}/${encodeURIComponent(
				car2
			)}`
		)
		if (!response.ok) throw new Error(`Ошибка ${response.status}`)

		const data = await response.json()
		displayComparisonResults(data, car1, car2)
		updateStatus(`✅ Сравнение завершено`, 'success')
	} catch (error) {
		updateStatus(`❌ Ошибка сравнения: ${error.message}`, 'error')
	}
}

// Отображение результатов сравнения
function displayComparisonResults(data, car1, car2) {
	resultsContainer.style.display = 'block'
	resultsTitle.textContent = `Сравнение: ${car1} vs ${car2}`

	const summary = data.summary || {}
	const comparison = data.comparison || {}

	let html = `
        <div class="comparison-results">
            <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 20px; margin-bottom: 30px;">
                <div class="stat-card" style="border: 2px solid #1a2980;">
                    <h4 style="color: #1a2980; text-align: center;">${car1}</h4>
                    ${displaySimpleStats(comparison.car1?.stats || {})}
                </div>
                <div class="stat-card" style="border: 2px solid #26d0ce;">
                    <h4 style="color: #26d0ce; text-align: center;">${car2}</h4>
                    ${displaySimpleStats(comparison.car2?.stats || {})}
                </div>
            </div>
            
            <div style="background: white; padding: 20px; border-radius: 12px; border: 1px solid #e0e0e0;">
                <h4 style="text-align: center; color: #333; margin-bottom: 20px;">
                    <i class="fas fa-chart-line"></i> Сводка сравнения
                </h4>
                
                <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 15px; text-align: center;">
                    <div>
                        <div style="font-size: 12px; color: #666;">Разница в средней цене</div>
                        <div style="font-size: 24px; font-weight: bold; color: #1a2980;">
                            ${formatPrice(summary.price_difference_avg || 0)}
                        </div>
                    </div>
                    
                    <div>
                        <div style="font-size: 12px; color: #666;">Общих категорий</div>
                        <div style="font-size: 24px; font-weight: bold; color: #1a2980;">
                            ${summary.common_categories_count || 0}
                        </div>
                    </div>
                    
                    <div>
                        <div style="font-size: 12px; color: #666;">Более дешевый</div>
                        <div style="font-size: 20px; font-weight: bold; color: #4CAF50;">
                            ${summary.cheaper_on_avg || 'N/A'}
                        </div>
                    </div>
                </div>
            </div>
        </div>
    `

	resultsContent.innerHTML = html
	resultsContainer.scrollIntoView({ behavior: 'smooth' })
}

// ==================== УТИЛИТЫ ====================

// Простая статистика для сравнения
function displaySimpleStats(stats) {
	return `
        <div style="text-align: left; padding: 10px;">
            <div><strong>Запчастей:</strong> ${stats.total_parts || 0}</div>
            <div><strong>Средняя цена:</strong> ${formatPrice(
							stats.avg_price || 0
						)}</div>
            <div><strong>В наличии:</strong> ${stats.total_in_stock || 0}</div>
            <div><strong>Категорий:</strong> ${
							stats.categories_count || 0
						}</div>
        </div>
    `
}

// Показать загрузку
function showLoading() {
	resultsContainer.style.display = 'block'
	resultsTitle.textContent = 'Загрузка...'
	resultsContent.innerHTML = `
        <div style="text-align: center; padding: 60px 20px;">
            <div class="spinner"></div>
            <p>Идет загрузка данных...</p>
        </div>
    `
}

// Показать ошибку
function showError(message, carModel) {
	resultsContainer.style.display = 'block'
	resultsTitle.textContent = 'Ошибка поиска'
	resultsContent.innerHTML = `
        <div style="text-align: center; padding: 40px 20px;">
            <i class="fas fa-exclamation-triangle" style="font-size: 48px; color: #F44336; margin-bottom: 20px;"></i>
            <h4>${message}</h4>
            <p style="margin: 20px 0;">Попробуйте одно из популярных названий:</p>
            <div style="display: flex; flex-wrap: wrap; gap: 10px; justify-content: center;">
                ${suggestionButtonsHTML()}
            </div>
        </div>
    `
}

// Скрыть результаты
function hideResults() {
	resultsContainer.style.display = 'none'
	resultsContent.innerHTML = ''
}

// Обновить статус
function updateStatus(message, type = 'info') {
	statusMessage.textContent = message
	statusMessage.className = 'status'

	const colors = {
		success: '#4CAF50',
		error: '#F44336',
		warning: '#FF9800',
		info: '#2196F3',
	}

	statusMessage.style.borderLeft = `4px solid ${colors[type] || colors.info}`
	statusMessage.style.background = `${colors[type] || colors.info}15`
}

// Форматирование цены
function formatPrice(price) {
	if (typeof price !== 'number') return '0 ₽'
	return price.toLocaleString('ru-RU') + ' ₽'
}

// Цвет статуса наличия
function getStockColor(quantity) {
	if (quantity > 10) return '#4CAF50'
	if (quantity > 0) return '#FF9800'
	return '#F44336'
}

// Текст статуса наличия
function getStockStatus(quantity) {
	if (quantity > 10) return 'В наличии'
	if (quantity > 0) return 'Мало'
	return 'Нет в наличии'
}

// HTML для кнопок подсказок
function suggestionButtonsHTML() {
	return Array.from(suggestionButtons)
		.map(
			(button) =>
				`<button onclick="carModelInput.value='${button.getAttribute(
					'data-model'
				)}'; handleSearch()" 
                class="suggestion-btn">${button.textContent}</button>`
		)
		.join('')
}

// Глобальные функции для использования в HTML
window.handleSearch = handleSearch
window.hideResults = hideResults

// Функции для загрузки автомобилей с дорогими/дешевыми запчастями
async function loadExpensiveCars() {
	updateStatus('Загрузка автомобилей с дорогими запчастями...', 'info')
	showLoading()

	try {
		const response = await fetch(`${API_BASE_URL}/cars/expensive`)
		if (!response.ok) throw new Error(`Ошибка ${response.status}`)

		const data = await response.json()
		displayCarsList(data.cars, 'дорогими', '#8B0000')
		updateStatus(`✅ Найдено ${data.count} автомобилей`, 'success')
	} catch (error) {
		updateStatus(`❌ ${error.message}`, 'error')
	}
}

async function loadCheapestCars() {
	updateStatus('Загрузка автомобилей с дешевыми запчастями...', 'info')
	showLoading()

	try {
		const response = await fetch(`${API_BASE_URL}/cars/cheapest`)
		if (!response.ok) throw new Error(`Ошибка ${response.status}`)

		const data = await response.json()
		displayCarsList(data.cars, 'дешевыми', '#006400')
		updateStatus(`✅ Найдено ${data.count} автомобилей`, 'success')
	} catch (error) {
		updateStatus(`❌ ${error.message}`, 'error')
	}
}

// Отображение списка автомобилей
function displayCarsList(cars, type, color) {
	resultsContainer.style.display = 'block'
	resultsTitle.textContent = `Автомобили с самыми ${type} запчастями`

	if (!cars || cars.length === 0) {
		resultsContent.innerHTML = `
            <div style="text-align: center; padding: 40px; color: #666;">
                <i class="fas fa-search" style="font-size: 48px; margin-bottom: 20px; opacity: 0.5;"></i>
                <h4>Автомобили не найдены</h4>
                <p>Нет данных о ценах запчастей</p>
            </div>
        `
		return
	}

	let html = `
        <div style="margin-bottom: 25px;">
            <div style="background: ${
							type === 'дорогими'
								? 'linear-gradient(135deg, #8B0000 0%, #FF4500 100%)'
								: 'linear-gradient(135deg, #006400 0%, #00FF00 100%)'
						}; 
                     color: white; padding: 20px; border-radius: 12px; text-align: center; margin-bottom: 25px;">
                <div style="font-size: 14px; margin-bottom: 5px;">Топ ${
									cars.length
								} автомобилей</div>
                <div style="font-size: 24px; font-weight: bold;">
                    С самыми ${type} запчастями
                </div>
            </div>
            
            <div style="overflow-x: auto;">
                <table style="width: 100%; border-collapse: collapse; background: white; border-radius: 12px; overflow: hidden;">
                    <thead>
                        <tr style="background: linear-gradient(135deg, #1a2980 0%, #26d0ce 100%); color: white;">
                            <th style="padding: 15px; text-align: left;">#</th>
                            <th style="padding: 15px; text-align: left;">Автомобиль</th>
                            <th style="padding: 15px; text-align: left;">Запчастей</th>
                            <th style="padding: 15px; text-align: left;">Макс. цена</th>
                            <th style="padding: 15px; text-align: left;">Мин. цена</th>
                            <th style="padding: 15px; text-align: left;">Средняя</th>
                        </tr>
                    </thead>
                    <tbody>
    `

	cars.forEach((car, index) => {
		html += `
            <tr style="border-bottom: 1px solid #f0f0f0;">
                <td style="padding: 15px; font-weight: bold; color: #666;">${
									index + 1
								}</td>
                <td style="padding: 15px;">
                    <div style="font-weight: bold; color: #1a2980;">${
											car.brand
										} ${car.model}</div>
                    <div style="font-size: 12px; color: #666;">${
											car.production_years || ''
										}</div>
                </td>
                <td style="padding: 15px; color: #666;">${car.parts_count}</td>
                <td style="padding: 15px;">
                    <div style="font-weight: bold; color: ${color};">${formatPrice(
			car.max_price
		)}</div>
                </td>
                <td style="padding: 15px;">
                    <div style="font-weight: bold; color: #333;">${formatPrice(
											car.min_price
										)}</div>
                </td>
                <td style="padding: 15px;">
                    <div style="font-weight: bold; color: #333;">${formatPrice(
											car.avg_price
										)}</div>
                </td>
            </tr>
        `
	})

	html += `
                    </tbody>
                </table>
            </div>
            
            <div style="margin-top: 30px; padding: 20px; background: #f8f9fa; border-radius: 12px; border-left: 4px solid ${color};">
                <h4 style="color: ${color}; margin-bottom: 10px;">
                    <i class="fas fa-info-circle"></i> Как формируется рейтинг
                </h4>
                <p style="color: #666; margin: 0;">
                    ${
											type === 'дорогими'
												? 'Для дорогих: сортировка по максимальной цене запчасти'
												: 'Для дешевых: сортировка по минимальной цене запчасти'
										}
                </p>
            </div>
        </div>
    `

	resultsContent.innerHTML = html
	resultsContainer.scrollIntoView({ behavior: 'smooth' })
}

// Функция отображения расходников (адаптированная под новый формат)
function displayConsumablesResults(data, carModel) {
	resultsContainer.style.display = 'block'

	const carModelName = data.car_model || carModel
	const consumables = data.consumables || []
	const count = data.count || 0
	const categories = data.categories || []

	resultsTitle.textContent = `Расходники для ТО: ${carModelName}`

	let html = `
        <div class="results-summary">
            <div class="stats-grid">
                <div class="stat-card" style="background: linear-gradient(135deg, #1a2980 0%, #26d0ce 100%); color: white;">
                    <div class="stat-label" style="color: #fff">Всего расходников</div>
                    <div class="stat-value" style="color: #fff">${count}</div>
                </div>
    `

	if (consumables.length > 0) {
		// Рассчитываем общую стоимость
		const totalPrice = consumables.reduce(
			(sum, item) => sum + (item.price || 0),
			0
		)
		const avgPrice = totalPrice / count

		html += `
                <div class="stat-card" style="background: #4CAF50; color: white;">
                    <div class="stat-label" style="color: #fff">Общая стоимость</div>
                    <div class="stat-value" style="color: #fff">${formatPrice(
											totalPrice
										)}</div>
                </div>
                <div class="stat-card" style="background: #FF9800; color: white;">
                    <div class="stat-label" style="color: #fff">Средняя цена</div>
                    <div class="stat-value" style="color: #fff">${formatPrice(
											avgPrice
										)}</div>
                </div>
                <div class="stat-card" style="background: #9C27B0; color: white;">
                    <div class="stat-label" style="color: #fff">Категории</div>
                    <div class="stat-value" style="color: #fff">${
											categories.length
										}</div>
                </div>
            </div>
        `

		// Группируем по типу расходника
		const groupedByType = {}
		consumables.forEach((item) => {
			const itemName = (item.part_name || '').toLowerCase()
			let type = 'Другие расходники'

			if (itemName.includes('масло') || itemName.includes('жидкость'))
				type = 'Жидкости'
			else if (itemName.includes('фильтр')) type = 'Фильтры'
			else if (itemName.includes('свеч')) type = 'Свечи'
			else if (item.category && item.category.includes('фильтр'))
				type = 'Фильтры'
			else if (item.category && item.category.includes('свеч')) type = 'Свечи'

			if (!groupedByType[type]) groupedByType[type] = []
			groupedByType[type].push(item)
		})

		html += `<div class="consumables-by-type">`

		// Отображаем по группам
		Object.entries(groupedByType).forEach(([type, items]) => {
			const typeTotal = items.reduce((sum, item) => sum + (item.price || 0), 0)

			html += `
                <div class="consumable-type-section">
                    <h4 style="color: #333; margin-bottom: 15px; padding-bottom: 10px; border-bottom: 2px solid #e0e0e0; display: flex; align-items: center;">
                        <i class="fas ${getConsumableIcon(
													type
												)}" style="margin-right: 10px; color: #1a2980;"></i>
                        ${type} 
                        <span style="margin-left: auto; font-size: 14px; color: #666;">
                            ${items.length} шт. • ${formatPrice(typeTotal)}
                        </span>
                    </h4>
                    <div class="consumable-items">
            `

			items.forEach((item) => {
				const stockColor = getStockColor(item.quantity_in_stock)
				const stockText = getStockStatus(item.quantity_in_stock)

				html += `
                    <div class="consumable-item" style="border-left-color: ${stockColor}">
                        <div style="display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 10px;">
                            <div style="flex: 1;">
                                <h5 style="margin: 0 0 5px 0; color: #333; font-size: 16px;">
                                    ${item.part_name || 'Расходник'}
                                </h5>
                                ${
																	item.description
																		? `
                                    <p style="color: #666; margin: 0; font-size: 14px;">${item.description}</p>
                                `
																		: ''
																}
                            </div>
                            <div style="margin-left: 20px; text-align: right; min-width: 120px;">
                                <div style="font-size: 20px; font-weight: bold; color: #1a2980;">
                                    ${formatPrice(item.price || 0)}
                                </div>
                                <div style="font-size: 12px; color: #666; margin-top: 5px;">
                                    <i class="fas fa-barcode"></i> ${
																			item.part_number || 'N/A'
																		}
                                </div>
                            </div>
                        </div>
                        
                        <div style="display: flex; flex-wrap: wrap; gap: 15px; font-size: 13px; color: #666; padding-top: 10px; border-top: 1px solid #eee;">
                            <div style="display: flex; align-items: center;">
                                <i class="fas fa-industry" style="margin-right: 5px;"></i>
                                ${item.manufacturer || 'Неизвестно'}
                            </div>
                            
                            <div style="display: flex; align-items: center; color: ${stockColor};">
                                <i class="fas fa-boxes" style="margin-right: 5px;"></i>
                                ${stockText} (${
					item.quantity_in_stock || 0
				} шт.)
                            </div>
                            
                            ${
															item.category
																? `
                                <div style="display: flex; align-items: center;">
                                    <i class="fas fa-tag" style="margin-right: 5px;"></i>
                                    ${item.category}
                                </div>
                            `
																: ''
														}
                            
                            ${
															item.compatibility_notes
																? `
                                <div style="display: flex; align-items: center;">
                                    <i class="fas fa-info-circle" style="margin-right: 5px; color: #2196F3;"></i>
                                    ${item.compatibility_notes}
                                </div>
                            `
																: ''
														}
                        </div>
                    </div>
                `
			})

			html += `
                    </div>
                </div>
            `
		})

		html += `</div>`

		// Добавим сводную информацию
		html += `
            <div style="margin-top: 30px; padding: 20px; background: #E8F5E9; border-radius: 12px; border-left: 4px solid #4CAF50;">
                <h4 style="color: #2E7D32; margin-bottom: 10px; display: flex; align-items: center;">
                    <i class="fas fa-calculator" style="margin-right: 10px;"></i>
                    Сводка по ТО
                </h4>
                <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 15px;">
                    <div>
                        <div style="font-size: 12px; color: #666;">Общая стоимость ТО</div>
                        <div style="font-size: 24px; font-weight: bold; color: #2E7D32;">${formatPrice(
													totalPrice
												)}</div>
                    </div>
                    <div>
                        <div style="font-size: 12px; color: #666;">Количество позиций</div>
                        <div style="font-size: 24px; font-weight: bold; color: #1a2980;">${count}</div>
                    </div>
                    <div>
                        <div style="font-size: 12px; color: #666;">Категории</div>
                        <div style="font-size: 16px; font-weight: 500; color: #666;">${categories.join(
													', '
												)}</div>
                    </div>
                </div>
                <p style="color: #666; margin-top: 15px; font-size: 14px;">
                    <i class="fas fa-lightbulb" style="color: #FF9800; margin-right: 5px;"></i>
                    Рекомендуемая периодичность замены: каждые 10,000-15,000 км
                </p>
            </div>
        `
	} else {
		html += `
                </div>
            </div>
            
            <div style="text-align: center; padding: 40px 20px; color: #666;">
                <i class="fas fa-oil-can" style="font-size: 48px; margin-bottom: 20px; opacity: 0.5;"></i>
                <h4 style="margin-bottom: 10px;">Расходники не найдены</h4>
                <p>Для автомобиля "${carModelName}" нет расходников для ТО в базе данных.</p>
                <div style="margin-top: 20px;">
                    <p style="font-size: 14px; color: #999;">Категории в базе: ${
											categories.join(', ') || 'нет данных'
										}</p>
                </div>
            </div>
        `
	}

	html += `</div>`
	resultsContent.innerHTML = html
	resultsContainer.scrollIntoView({ behavior: 'smooth' })
}

// Вспомогательная функция для иконок
function getConsumableIcon(type) {
	if (type.includes('Жидкости')) return 'fa-tint'
	if (type.includes('Фильтр')) return 'fa-filter'
	if (type.includes('Свеч')) return 'fa-bolt'
	return 'fa-cog'
}

// Вспомогательные функции (должны быть уже определены)
function formatPrice(price) {
	if (typeof price !== 'number') return '0 ₽'
	return price.toLocaleString('ru-RU') + ' ₽'
}

function getStockColor(quantity) {
	if (quantity > 10) return '#4CAF50'
	if (quantity > 0) return '#FF9800'
	return '#F44336'
}

function getStockStatus(quantity) {
	if (quantity > 10) return 'В наличии'
	if (quantity > 0) return 'Мало'
	return 'Нет в наличии'
}

// Вспомогательная функция для иконок
function getConsumableIcon(type) {
	if (type.includes('Жидкости')) return 'fa-tint'
	if (type.includes('Фильтр')) return 'fa-filter'
	if (type.includes('Свеч')) return 'fa-bolt'
	return 'fa-cog'
}

// Вспомогательная функция форматирования цены
function formatPrice(price) {
	if (typeof price !== 'number') return '0 ₽'
	return price.toLocaleString('ru-RU') + ' ₽'
}

// Добавляем функции в глобальную область видимости
window.loadExpensiveCars = loadExpensiveCars
window.loadCheapestCars = loadCheapestCars
