# Two hidden tanh layers with explicit backpropagation.
fit_mlp <- function(x, y, penalty) {
  shapes <- c(ncol(x) + 1L, 24L, 8L, 1L)
  sizes <- (head(shapes, -1) + c(0L, 1L, 1L)) * tail(shapes, -1)
  offsets <- c(0, cumsum(sizes))
  unpack <- function(parameters, layer)
    matrix(parameters[seq.int(offsets[layer] + 1L, offsets[layer + 1L])],
           ncol = shapes[layer + 1L])
  forward <- function(parameters, inputs) {
    a <- cbind(1, inputs)
    w1 <- unpack(parameters, 1)
    w2 <- unpack(parameters, 2)
    w3 <- unpack(parameters, 3)
    h1 <- tanh(a %*% w1)
    h2 <- tanh(cbind(1, h1) %*% w2)
    list(a = a, h1 = h1, h2 = h2, w2 = w2, w3 = w3,
         prediction = cbind(1, h2) %*% w3)
  }
  objective <- function(weights) {
    residual <- forward(weights, x)$prediction - y
    mean(residual^2) / 2 + penalty * sum(weights^2) / 2
  }
  gradient <- function(weights) {
    cache <- forward(weights, x)
    error <- (cache$prediction - y) / length(y)
    d2 <- (error %*% t(cache$w3[-1, , drop = FALSE])) * (1 - cache$h2^2)
    d1 <- (d2 %*% t(cache$w2[-1, , drop = FALSE])) * (1 - cache$h1^2)
    c(crossprod(cache$a, d1),
      crossprod(cbind(1, cache$h1), d2),
      crossprod(cbind(1, cache$h2), error)) + penalty * weights
  }
  weights <- optim(rnorm(sum(sizes), sd = .08), objective, gradient, method = "L-BFGS-B",
                   control = list(maxit = 300L))$par
  function(new_x) as.vector(forward(weights, new_x)$prediction)
}
fit_ridge <- function(x, y, penalty) {
  x <- cbind(1, x)
  regularizer <- diag(c(0, rep(penalty, ncol(x) - 1L)))
  weights <- solve(crossprod(x) / nrow(x) + regularizer, crossprod(x, y) / nrow(x))
  function(new_x) as.vector(cbind(1, new_x) %*% weights)
}
