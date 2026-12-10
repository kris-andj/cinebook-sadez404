import { createRouter, createWebHistory } from 'vue-router'
import Home from './views/Home.vue'
import Movie from './views/Movie.vue'
import Seats from './views/Seats.vue'
import Login from './views/Login.vue'
import MyReservations from './views/MyReservations.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', component: Home },
    { path: '/movie/:id', component: Movie },
    { path: '/screening/:id', component: Seats },
    { path: '/login', component: Login },
    { path: '/my', component: MyReservations },
  ],
})

export default router
